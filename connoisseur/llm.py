"""Talking to the AI.

The app needs one thing from an AI model: send it some text, get text back.

    client.complete(system_msg, prompt_txt)

`get_client()` picks a connection from environment variables, so no key is ever written in the code:

    IBM watsonx.ai (the service used in the course)
        WATSONX_APIKEY, WATSONX_PROJECT_ID, optional WATSONX_URL

    Any service that speaks the common "chat completions" format
    (Groq, Google Gemini, OpenRouter, Ollama, or a model running on your own computer)
        LLM_BASE_URL, LLM_MODEL, optional LLM_API_KEY
"""

from __future__ import annotations

import os
import time

import httpx

TEXT_MODEL = "ibm/granite-4-h-small"
WATSONX_API_VERSION = "2025-11-12"  # same as the ibm-watsonx-ai 1.4.7 package used in the course
RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}


class AIUnavailable(RuntimeError):
    """The AI could not be reached or refused the request. The message is safe to show to people."""


class ChatClient:
    """What every connection has in common. Each service below only says how to address the request."""

    label = "AI"

    def __init__(self, model, timeout=120.0, retries=3, transport=None):
        self.model = model
        self.retries = retries
        self.http = httpx.Client(timeout=timeout, transport=transport)

    def complete(self, system_msg, prompt_txt) -> str:
        """Send one message and return the reply, retrying if the service is briefly busy."""
        messages = [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": prompt_txt},
        ]
        # A finished form is short. The extra room is for models that think in writing before they answer.
        settings = {"temperature": 0, "max_tokens": 4000}
        reason = "it did not answer"
        for attempt in range(self.retries):
            if attempt:
                time.sleep(2**attempt)
            try:
                url, headers, params, body = self._request(messages)
                response = self.http.post(url, headers=headers, params=params, json={**body, **settings})
            except httpx.TransportError as error:
                reason = f"the connection failed ({type(error).__name__})"
                continue
            if response.status_code == 200:
                try:
                    return (response.json()["choices"][0]["message"]["content"] or "").strip()
                except (ValueError, KeyError, IndexError, TypeError):
                    reason = "it sent an answer that could not be read"
                    continue
            reason = f"it answered with error {response.status_code}"
            if response.status_code == 400 and settings:
                settings = {}  # some models refuse such settings, so ask again without them
            elif response.status_code not in RETRYABLE_STATUS:
                break
        raise AIUnavailable(f"The AI service ({self.label}) is not available: {reason}.")

    def _request(self, messages):
        """Return (url, headers, query parameters, body) for this service."""
        raise NotImplementedError


class WatsonxClient(ChatClient):
    """IBM watsonx.ai, using the same model as the course."""

    def __init__(self, api_key, project_id, url="https://us-south.ml.cloud.ibm.com",
                 model=TEXT_MODEL, **options):
        super().__init__(model, **options)
        self.api_key = api_key
        self.project_id = project_id
        self.url = url.rstrip("/")
        self.label = f"IBM watsonx.ai, {model}"
        self._token = ""
        self._token_expires = 0.0

    def _bearer_token(self) -> str:
        """IBM swaps the permanent key for a pass that lasts an hour. Renew it when it is nearly up."""
        if time.time() > self._token_expires - 120:
            response = self.http.post(
                "https://iam.cloud.ibm.com/identity/token",
                data={"grant_type": "urn:ibm:params:oauth:grant-type:apikey", "apikey": self.api_key},
            )
            if response.status_code != 200:
                raise AIUnavailable("IBM Cloud did not accept the API key. Check WATSONX_APIKEY.")
            payload = response.json()
            self._token = payload["access_token"]
            self._token_expires = time.time() + float(payload.get("expires_in", 3600))
        return self._token

    def _request(self, messages):
        return (
            f"{self.url}/ml/v1/text/chat",
            {"Authorization": f"Bearer {self._bearer_token()}"},
            {"version": WATSONX_API_VERSION},
            {"model_id": self.model, "project_id": self.project_id, "messages": messages},
        )


class CompatibleClient(ChatClient):
    """Any service that offers the widely used /chat/completions address."""

    def __init__(self, base_url, model, api_key="", label="", **options):
        super().__init__(model, **options)
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.label = label or model

    def _request(self, messages):
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        return f"{self.base_url}/chat/completions", headers, None, {"model": self.model, "messages": messages}


def get_client(env=None):
    """Return the AI connection described by the environment, or None when none is set up."""
    env = os.environ if env is None else env
    if env.get("WATSONX_APIKEY") and env.get("WATSONX_PROJECT_ID"):
        return WatsonxClient(
            api_key=env["WATSONX_APIKEY"],
            project_id=env["WATSONX_PROJECT_ID"],
            url=env.get("WATSONX_URL") or "https://us-south.ml.cloud.ibm.com",
            model=env.get("LLM_MODEL") or TEXT_MODEL,
        )
    if env.get("LLM_BASE_URL") and env.get("LLM_MODEL"):
        return CompatibleClient(
            base_url=env["LLM_BASE_URL"],
            model=env["LLM_MODEL"],
            api_key=env.get("LLM_API_KEY", ""),
            label=env.get("LLM_LABEL", ""),
        )
    return None
