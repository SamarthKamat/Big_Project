"""One front door for new restaurants, shared by the command line and the website."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

from .evidence import check_card
from .llm import AIUnavailable, get_client
from .offline_reader import read_without_ai
from .schema import FIELD_LABELS, Restaurant
from .structuring import Step, StructuringError, structure_restaurant

BUILT_IN_READER = "Built-in reader (no AI)"


@dataclass
class NewEntry:
    card: Restaurant
    findings: Dict[str, object]  # where each fact was found, see evidence.py
    steps: List[Step]
    reader: str  # which reader filled in the card, always shown to the person
    note: str = ""

    def boxes_to_check(self) -> List[str]:
        """Names of the boxes whose content was not found in the description."""
        unsure = []
        for name, found in self.findings.items():
            group = found if isinstance(found, list) else [found]
            if any(f.status == "missing" for f in group):
                unsure.append(FIELD_LABELS[name])
        return unsure


def new_data_entry_process(description: str, client=None, use_ai: bool = True) -> NewEntry:
    """Turn a raw description into a checked card, ready for a person to approve.

    Uses the AI when one is set up. If there is none, or it cannot be reached, a simple built-in
    reader takes over so the app keeps working, and the entry says so. Nothing is saved here:
    saving only happens after the person confirms.
    """
    client = (client or get_client()) if use_ai else None
    note = ""
    if client is not None:
        try:
            result = structure_restaurant(description, client.complete)
            return NewEntry(result.card, check_card(description, result.card.model_dump()),
                            result.steps, client.label)
        except AIUnavailable as problem:
            note = f"{problem} The built-in reader was used instead."

    card = read_without_ai(description)
    return NewEntry(card, check_card(description, card.model_dump()), [], BUILT_IN_READER, note)


__all__ = ["NewEntry", "new_data_entry_process", "StructuringError", "BUILT_IN_READER"]
