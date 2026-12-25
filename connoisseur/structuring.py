"""From a messy paragraph to a finished card.

Four roles work together:

    Reader        the AI reads the paragraph and fills in a card
    Inspector     ordinary code checks that the card follows the rules in schema.py
    Fixer         if the card fails, the AI gets it back together with the Inspector's note
    Fact-checker  ordinary code corrects the rating and the dollar signs, and sends the card back
                  to the Fixer once if some of its words are not in the paragraph at all

Every step is recorded, so the website can show exactly what happened.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Callable, List

from pydantic import ValidationError

from .evidence import DOLLARS, check_card
from .llm import AIUnavailable
from .prompts import (
    JSON_auto_repair_prompts,
    restaurant_data_structure_prompt_generation,
    second_look_prompts,
)
from .schema import FIELD_LABELS, Restaurant, explain_problems

MAX_REPAIRS = 5
MAX_DESCRIPTION_LENGTH = 4000


class StructuringError(RuntimeError):
    """The paragraph could not be turned into a valid card. Nothing should be saved."""


@dataclass
class Step:
    role: str  # "reader", "trimmer", "fixer" or "fact-checker"
    output: str
    problems: List[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.problems


@dataclass
class StructuringResult:
    card: Restaurant
    steps: List[Step]

    @property
    def repairs(self) -> int:
        return sum(step.role == "fixer" for step in self.steps)


def trim_to_json(text: str) -> str:
    """Drop anything around the outermost { }, such as ```json fences or a chatty first line."""
    start, end = text.find("{"), text.rfind("}")
    return text[start : end + 1] if 0 <= start < end else text


def correct_numbers(paragraph: str, card: Restaurant) -> tuple:
    """Fix the rating and price when the paragraph states them plainly.

    A wrong number is still a valid number, so the Inspector cannot notice it. AI models are
    known to miscount symbols such as $$$$, while ordinary code never does.
    """
    facts = {}
    ratings = {float(n) for n in re.findall(r"(\d(?:\.\d+)?)\s*/\s*5\b", paragraph)}
    prices = {len(run) for run in DOLLARS.findall(paragraph)}
    if len(ratings) == 1 and max(ratings) <= 5:
        facts["rating"] = ratings.pop()
    if len(prices) == 1 and max(prices) <= 5:
        facts["price_range"] = prices.pop()

    corrections = [
        f"{FIELD_LABELS[name]}: the AI wrote {getattr(card, name)}, the description says {true_value}."
        for name, true_value in facts.items()
        if getattr(card, name) != true_value
    ]
    return card.model_copy(update=facts), corrections


def entries_not_found(paragraph: str, card: Restaurant) -> dict:
    """The worded entries that the paragraph does not support. Numbers have their own check above."""
    doubtful = {}
    for name, found in check_card(paragraph, card.model_dump()).items():
        group = found if isinstance(found, list) else [found]
        if name not in ("rating", "price_range") and any(f.status == "missing" for f in group):
            doubtful[name] = getattr(card, name)
    return doubtful


def take_second_look(paragraph: str, card: Restaurant, ask_ai: Callable[[str, str], str]) -> tuple:
    """Send doubtful entries back to the AI, once.

    A new answer only counts if its words really are in the paragraph. Otherwise the old entry stays
    and is marked on the card, so that a person can decide.
    """
    doubtful = entries_not_found(paragraph, card)
    if not doubtful:
        return card, []
    remarks = [f'{FIELD_LABELS[name]}: the words "{", ".join(value) if isinstance(value, list) else value}" '
               "are not in the description." for name, value in doubtful.items()]
    steps = [Step("fact-checker", card.model_dump_json(indent=4), remarks)]
    try:
        proposal = json.loads(trim_to_json(ask_ai(*second_look_prompts(paragraph, doubtful))))
    except (AIUnavailable, ValueError):
        return card, steps
    if not isinstance(proposal, dict):
        return card, steps
    improved = card
    for name in doubtful:
        try:
            attempt = Restaurant.model_validate({**improved.model_dump(), name: proposal.get(name)})
        except ValidationError:
            continue
        if name not in entries_not_found(paragraph, attempt):
            improved = attempt
    if improved != card:
        steps.append(Step("fixer", improved.model_dump_json(indent=4)))
    return improved, steps


def structure_restaurant(
    paragraph: str,
    ask_ai: Callable[[str, str], str],
    max_repairs: int = MAX_REPAIRS,
) -> StructuringResult:
    """Turn one restaurant description into a validated card.

    `ask_ai(system_msg, prompt_txt)` is any function that sends a message to an AI and returns
    its reply. The number of repairs is limited so that a confused AI can never loop forever.
    """
    paragraph = re.sub(r"\s+", " ", paragraph or "").strip()
    if len(paragraph) < 40:
        raise StructuringError("That description is too short. Please write at least a sentence or two.")
    if len(paragraph) > MAX_DESCRIPTION_LENGTH:
        raise StructuringError(
            f"That description is too long. Please keep it under {MAX_DESCRIPTION_LENGTH} characters."
        )

    steps: List[Step] = []
    candidate = ask_ai(*restaurant_data_structure_prompt_generation(paragraph))
    role = "reader"

    while True:
        try:
            card = Restaurant.model_validate_json(candidate)
            steps.append(Step(role, candidate))
            break
        except ValidationError as error:
            steps.append(Step(role, candidate, explain_problems(error)))
            report = error.json(include_url=False, include_context=False)

        # A free fix first: the card may be fine apart from words wrapped around it.
        trimmed = trim_to_json(candidate)
        if trimmed != candidate:
            candidate, role = trimmed, "trimmer"
            continue

        if sum(step.role == "fixer" for step in steps) >= max_repairs:
            raise StructuringError(
                "The AI could not produce a valid card for this description. Nothing was saved."
            )
        # The Fixer also gets the paragraph, so a missing box is filled from facts and not a guess.
        report += f"\n\nOriginal description, the only source of facts:\n{paragraph}"
        candidate = ask_ai(*JSON_auto_repair_prompts(candidate, report))
        role = "fixer"

    card, corrections = correct_numbers(paragraph, card)
    if corrections:
        steps.append(Step("fact-checker", card.model_dump_json(indent=4), corrections))
    card, more_steps = take_second_look(paragraph, card, ask_ai)
    return StructuringResult(card, steps + more_steps)
