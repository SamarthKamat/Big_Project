"""The fact-checker.

An AI can write a confident sentence that is simply not true. So after a card is filled in,
ordinary code (no AI) goes back to the original paragraph and looks for each fact:

    "exact"     the words are there, in the same order
    "reworded"  most of the important words are there
    "missing"   the paragraph does not support it, a person should look
    "blank"     the card left this box empty, so there is nothing to check

It also returns where the words were found, which the website uses to highlight them.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

Span = Tuple[int, int]

WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")
NUMBER = re.compile(r"(?<![\w.$])\d(?:\.\d+)?(?![\w]|\.\d)")
DOLLARS = re.compile(r"\$+(?!\d)")
FILLER = set(
    "a an and are as at be but by for from has have in is it its of on or that the their there "
    "this to very was were which while who with your you".split()
)
SAYS_NOTHING = re.compile(  # "the text does not say" is an honest answer, not a fact to look for
    r"(?:not|none) (?:specified|described|mentioned|stated|given|provided|available)|unnamed restaurant|unknown|n/?a|none", re.I
)
REWORDED_THRESHOLD = 0.6


@dataclass
class Finding:
    status: str
    spans: List[Span] = field(default_factory=list)
    share_found: float = 0.0  # how many of the important words were found, 0 to 1

    def to_dict(self) -> dict:
        return {"status": self.status, "spans": [list(s) for s in self.spans],
                "share_found": round(self.share_found, 2)}


def _plain(word: str) -> str:
    """Compare words without caring about capitals, accents, possessives or plurals."""
    word = unicodedata.normalize("NFKD", word).encode("ascii", "ignore").decode() or word
    word = re.sub(r"['’]s$", "", word.lower())
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def _tokens(text: str) -> List[Tuple[str, int, int]]:
    return [(_plain(m.group()), m.start(), m.end()) for m in WORD.finditer(text)]


def find_phrase(paragraph: str, phrase: str) -> Finding:
    """Look for a phrase in the paragraph, first word for word, then loosely."""
    source, wanted = _tokens(paragraph), [t for t, _, _ in _tokens(phrase)]
    if not wanted or SAYS_NOTHING.fullmatch(phrase.strip()):
        return Finding("blank")

    words = [t for t, _, _ in source]
    for i in range(len(words) - len(wanted) + 1):
        if words[i : i + len(wanted)] == wanted:
            return Finding("exact", [(source[i][1], source[i + len(wanted) - 1][2])], 1.0)

    important = {w for w in wanted if w not in FILLER} or set(wanted)
    positions = [i for i, w in enumerate(words) if w in important]
    if not positions:
        return Finding("missing")

    # Find the stretch of text, not much longer than the phrase, that holds the most of its words.
    reach = max(12, 3 * len(wanted))
    best: List[int] = []
    for start in positions:
        inside = [p for p in positions if start <= p < start + reach]
        if len({words[p] for p in inside}) > len({words[p] for p in best}):
            best = inside
    share = len({words[p] for p in best}) / len(important)
    if share < REWORDED_THRESHOLD:
        return Finding("missing", [], share)
    return Finding("reworded", _join_neighbours(best, source), share)


def _join_neighbours(positions: List[int], source) -> List[Span]:
    """Turn word positions into highlight ranges, bridging gaps of up to two small words."""
    spans: List[List[int]] = []
    previous = None
    for p in positions:
        if previous is not None and p - previous <= 3 and all(
            source[k][0] in FILLER for k in range(previous + 1, p)
        ):
            spans[-1][1] = source[p][2]
        else:
            spans.append([source[p][1], source[p][2]])
        previous = p
    return [(a, b) for a, b in spans]


def find_rating(paragraph: str, rating: Optional[float]) -> Finding:
    if rating is None:
        return Finding("blank")
    matches = [m for m in NUMBER.finditer(paragraph) if abs(float(m.group()) - rating) < 1e-9]
    if not matches:
        return Finding("missing")

    def near_rating_word(match) -> int:
        around = paragraph[max(0, match.start() - 40) : match.end() + 25].lower()
        return any(w in around for w in ("star", "rat", "score", "/5", "out of"))

    best = max(matches, key=near_rating_word)
    return Finding("exact", [(best.start(), best.end())], 1.0)


def find_price(paragraph: str, price: Optional[int]) -> Finding:
    if price is None:
        return Finding("blank")
    for match in DOLLARS.finditer(paragraph):
        if len(match.group()) == price:
            return Finding("exact", [(match.start(), match.end())], 1.0)
    return Finding("missing")


def check_card(paragraph: str, card: dict) -> Dict[str, object]:
    """Check every box on a card. List boxes return one finding per entry."""
    findings: Dict[str, object] = {}
    for name, value in card.items():
        if name == "rating":
            findings[name] = find_rating(paragraph, value)
        elif name == "price_range":
            findings[name] = find_price(paragraph, value)
        elif isinstance(value, list):
            findings[name] = [find_phrase(paragraph, item) for item in value]
        elif isinstance(value, str) or value is None:
            findings[name] = find_phrase(paragraph, value or "")
    return findings


def findings_to_dict(findings: Dict[str, object]) -> dict:
    return {
        name: [f.to_dict() for f in found] if isinstance(found, list) else found.to_dict()
        for name, found in findings.items()
    }


def count_statuses(findings: Dict[str, object]) -> Dict[str, int]:
    totals = {"exact": 0, "reworded": 0, "missing": 0, "blank": 0}
    for found in findings.values():
        for finding in found if isinstance(found, list) else [found]:
            totals[finding.status] += 1
    return totals
