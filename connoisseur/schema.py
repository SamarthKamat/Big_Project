"""The index card.

Every restaurant is stored as one card with the same boxes in the same order.
If a box is missing or holds the wrong kind of thing (a word where a number should be),
the card is rejected. That single rule is what makes the data safe to search and compare.
"""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Restaurant(BaseModel):
    """One restaurant card. The field names are the ones the course asks for."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1)
    location: str = Field(min_length=1)
    type: str = Field(min_length=1)
    food_style: str = Field(min_length=1)
    rating: Optional[float] = Field(default=None, ge=0, le=5)
    price_range: Optional[int] = Field(default=None, ge=1, le=5)
    signatures: List[str] = Field(default_factory=list)
    vibe: Optional[str] = None
    environment: str = Field(min_length=1)
    shortcomings: List[str] = Field(default_factory=list)

    @field_validator("signatures", "shortcomings")
    @classmethod
    def drop_blank_entries(cls, items: List[str]) -> List[str]:
        return [item.strip() for item in items if item and item.strip()]


# Plain-English names for each box, used by the command line, the API and the website.
FIELD_LABELS = {
    "name": "Name",
    "location": "Where it is",
    "type": "Kind of place",
    "food_style": "Food",
    "rating": "Rating out of 5",
    "price_range": "Price ($ to $$$$$)",
    "signatures": "Famous for",
    "vibe": "Mood",
    "environment": "Setting",
    "shortcomings": "Complaints",
}

LIST_FIELDS = ("signatures", "shortcomings")
OPTIONAL_FIELDS = ("rating", "price_range", "vibe")


def explain_problems(error) -> List[str]:
    """Turn a pydantic ValidationError into sentences a person can act on."""
    problems = []
    for issue in error.errors():
        field = str(issue["loc"][0]) if issue["loc"] else ""
        label = FIELD_LABELS.get(field, field)
        kind = issue["type"]
        if kind == "json_invalid":
            problems.append("The text is not valid JSON, so the computer cannot read it as a card.")
        elif kind == "missing":
            problems.append(f'The box "{label}" is missing.')
        elif kind == "string_too_short":
            problems.append(f'The box "{label}" is empty.')
        elif field == "rating":
            problems.append(f'"{label}" must be a number from 0 to 5.')
        elif field == "price_range":
            problems.append(f'"{label}" must be a whole number from 1 to 5.')
        else:
            problems.append(f'"{label}" has a problem: {issue["msg"]}.')
    return problems
