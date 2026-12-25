"""The AI connection, tested against a pretend internet so no key or cost is involved."""

import json
import unittest
from unittest.mock import patch

import httpx

from connoisseur.llm import AIUnavailable, CompatibleClient, WatsonxClient, get_client


def answer(text):
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


class ConnectionTests(unittest.TestCase):
    def setUp(self):
        waiting = patch("connoisseur.llm.time.sleep")
        waiting.start()
        self.addCleanup(waiting.stop)

    def test_watsonx_swaps_the_key_for_a_token_once_and_sends_the_course_model(self):
        calls = []
        def ibm(request):
            calls.append(request)
            if request.url.host == "iam.cloud.ibm.com":
                return httpx.Response(200, json={"access_token": "pass", "expires_in": 3600})
            return answer(" hello ")
        client = WatsonxClient("secret", "project-1", transport=httpx.MockTransport(ibm))
        self.assertEqual(client.complete("be nice", "hi"), "hello")
        client.complete("be nice", "hi again")
        self.assertEqual([c.url.host for c in calls].count("iam.cloud.ibm.com"), 1)
        body = json.loads(calls[1].content)
        self.assertEqual(calls[1].url.path, "/ml/v1/text/chat")
        self.assertEqual(calls[1].headers["authorization"], "Bearer pass")
        self.assertEqual((body["model_id"], body["project_id"]), ("ibm/granite-4-h-small", "project-1"))
        self.assertEqual([m["role"] for m in body["messages"]], ["system", "user"])

    def test_a_busy_service_is_tried_again(self):
        replies = [httpx.Response(429), httpx.Response(503), answer("ok")]
        client = CompatibleClient("http://ai.test/v1/", "m", transport=httpx.MockTransport(lambda r: replies.pop(0)))
        self.assertEqual(client.complete("s", "p"), "ok")

    def test_a_model_that_refuses_extra_settings_is_asked_again_without_them(self):
        bodies = []
        def fussy(request):
            bodies.append(json.loads(request.content))
            return httpx.Response(400) if "temperature" in bodies[-1] else answer("ok")
        client = CompatibleClient("http://ai.test/v1", "m", transport=httpx.MockTransport(fussy))
        self.assertEqual(client.complete("s", "p"), "ok")
        self.assertGreaterEqual(bodies[0]["max_tokens"], 2000)  # room for models that think before they answer
        self.assertEqual(set(bodies[1]), {"model", "messages"})

    def test_a_refused_key_fails_at_once_and_never_shows_the_key(self):
        calls = []
        def refuse(request):
            calls.append(request)
            return httpx.Response(401, text="bad key sk-very-secret")
        client = CompatibleClient("http://ai.test/v1", "m", "sk-very-secret", transport=httpx.MockTransport(refuse))
        with self.assertRaises(AIUnavailable) as caught:
            client.complete("s", "p")
        self.assertEqual(len(calls), 1)
        self.assertNotIn("sk-very-secret", str(caught.exception))

    def test_lost_connections_and_garbled_answers_become_one_clear_error(self):
        def offline(request):
            raise httpx.ConnectError("no route")
        for behaviour in (offline, lambda r: httpx.Response(200, text="<html>")):
            client = CompatibleClient("http://ai.test/v1", "m", transport=httpx.MockTransport(behaviour))
            with self.assertRaises(AIUnavailable):
                client.complete("s", "p")

    def test_the_connection_is_chosen_from_the_environment(self):
        self.assertIsNone(get_client({}))
        self.assertIsNone(get_client({"WATSONX_APIKEY": "only half"}))
        self.assertIsInstance(get_client({"WATSONX_APIKEY": "k", "WATSONX_PROJECT_ID": "p"}), WatsonxClient)
        self.assertIsInstance(get_client({"LLM_BASE_URL": "http://x/v1", "LLM_MODEL": "m"}), CompatibleClient)


if __name__ == "__main__":
    unittest.main()
