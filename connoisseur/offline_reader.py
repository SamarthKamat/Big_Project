"""The built-in reader: no AI, just rules.

It looks for tell-tale words ("known for", "however", "$$", "4.5 stars") and copies what stands
next to them. It is instant and free but far less flexible than an AI, so it is only used when no
AI is connected, and the app always says when it was used.
"""

from __future__ import annotations

import re
from typing import List, Optional

from .schema import Restaurant

VENUES = (
    "taqueria|bistro|brasserie|trattoria|osteria|ristorante|pizzeria|steakhouse|chophouse|smokehouse|"
    "gastropub|brewpub|brewery|pub|tavern|diner|cafe|café|coffeehouse|coffee shop|bakery|patisserie|"
    "creamery|deli|delicatessen|food truck|food hall|noodle bar|noodle house|noodle shop|ramen bar|"
    "ramen shop|sushi bar|sushi counter|oyster bar|raw bar|wine bar|tapas bar|cocktail bar|juice bar|"
    "soup bar|izakaya|omakase|cantina|rotisserie|crab shack|seafood shack|shack|grill|grille|tearoom|"
    "tea house|dim sum house|dim sum parlor|barbecue joint|burger joint|joint|eatery|canteen|cafeteria|"
    "supper club|lounge|parlor|parlour|market|restaurant|kitchen|dining room|bar|spot"
)
MANNERS = (
    "casual|upscale|cozy|elegant|rustic|modern|contemporary|intimate|family-run|family-owned|"
    "family-friendly|fine-dining|fine dining|high-end|fast-casual|hip|trendy|classic|historic|vintage|"
    "retro|sleek|chic|lively|quaint|refined|romantic|neighborhood|beachfront|waterfront|rooftop|"
    "roadside|open-air|sophisticated|minimalist|bustling|laid-back|old-school|artisanal|white-tablecloth"
)
CUISINES = (
    "farm-to-table|plant-based|vegan|vegetarian|seafood|barbecue|BBQ|soul food|comfort food|fusion|"
    "street food|Californian|California|Baja-style|Baja|Mexican|Oaxacan|Tex-Mex|Peruvian|Brazilian|"
    "Argentinian|Argentine|Salvadoran|Cuban|Caribbean|Jamaican|Cajun|Creole|Southern|American|Hawaiian|"
    "French|Italian|Tuscan|Sicilian|Neapolitan|Spanish|Basque|Portuguese|Greek|Mediterranean|Turkish|"
    "Lebanese|Israeli|Moroccan|Persian|Middle Eastern|Ethiopian|Eritrean|Nigerian|Indian|Nepalese|"
    "Pakistani|Afghan|Burmese|Thai|Vietnamese|Laotian|Cambodian|Filipino|Malaysian|Indonesian|"
    "Singaporean|Chinese|Cantonese|Sichuan|Szechuan|Taiwanese|Hunan|Shanghainese|Japanese|Korean|"
    "Pan-Asian|Asian|German|Austrian|Polish|Russian|Ukrainian|Scandinavian|Nordic|British|Irish"
)
SIGNATURE_CUES = (
    r"known for|famous for|famed for|celebrated for|renowned for|loved for|beloved for|acclaimed for|"
    r"signature (?:dishes?|items?|plates?) (?:include|are|is|like|such as)|signatures? (?:include|are|is)|"
    r"specialt(?:y|ies) (?:include|are|is)|specializ(?:es|ing) in|must-(?:try|order|have)s?(?: dishes?)?"
    r"(?: include| are| is|:)?|don't miss|do not miss|standouts? (?:include|are|is)|"
    r"highlights? (?:include|are|is)|favorites? (?:include|are|is|like)|line up for|come for|"
    r"(?:be sure to |make sure to )?(?:try|order)|serving|serves|features|featuring|boasts|offers"
)
COMPLAINT_CUES = (
    r"however|unfortunately|downsides?|drawbacks?|be warned|complain\w*|criticiz\w*|the only (?:catch|issue|"
    r"complaint|gripe)|can be|tends? to|may find|noted? that|but|though|although|yet"
)
SETTING_WORDS = (
    r"patio|garden|courtyard|terrace|deck|rooftop|view|views|overlook\w*|dining room|interior|decor|"
    r"décor|booths?|counter|open kitchen|barn|warehouse|cottage|bungalow|pier|beach|waterfront|harbor|"
    r"ocean|vineyard|fireplace|candle\w*|murals?|brick|wood\w*|outdoor|open-air|alfresco|seating|space|"
    r"setting|tables?|walls?|windows?"
)
MOOD_WORDS = r"vibe|energy|atmosphere|ambiance|ambience|mood|feel|aura|charm|spirit"
SMALL = "of|the|de|la|le|del|di|da|du|el|los|las|les|and|&|y|e|at|on|by|n'"
OPENERS = set(
    "a an the in at on for from with if when while where nestled tucked located situated set perched "
    "hidden step head visit discover welcome experience there this these few just whether known famous "
    "located one don't expect prices guests diners regulars its it's".split()
)


def _sentences(text: str) -> List[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\"“])", text) if s.strip()]


def _clean(phrase: str) -> str:
    phrase = re.sub(r"^(?:and|or|the|a|an|its|their|our|both|with|like|such as)\s+", "", phrase.strip(" ,;:.-–—"), flags=re.I)
    return phrase.strip(" ,;:.\"“”")


def _rating(text: str) -> Optional[float]:
    number = r"(\d(?:\.\d{1,2})?)"
    for pattern in (
        number + r"\s*(?:-|–)?\s*(?:stars?\b|/\s*5|out of (?:5|five))",
        r"(?:rat(?:ed|ing|es)|scor(?:e|es|ed|ing)|holds?|earn(?:s|ed|ing)|boasts?|averag\w+)[^.$\d]{0,30}" + number,
        number + r"[^.\d]{0,12}rating",
        r"(?<![\w$.])(\d\.\d)(?![\w.]*\d)",
    ):
        for match in re.finditer(pattern, text, flags=re.I):
            value = float(match.group(1))
            if 0 < value <= 5:
                return value
    return None


def _price(text: str) -> Optional[int]:
    signs = re.search(r"\$+(?!\d)", text)
    return min(len(signs.group()), 5) if signs else None


def _name_and_location(text: str):
    proper = re.compile(
        r"[A-Z0-9][\w'’&-]*(?:\s+(?:(?:" + SMALL + r")\s+)*(?:[A-Z0-9][\w'’&-]*|&))*"
    )
    first = " ".join(_sentences(text)[:2])
    place = re.search(r"\b(?:in|near|outside|from|of|to)\s+((?:the\s+)?(?:[A-Z][\w'’.-]+)(?:\s+(?:[A-Z][\w'’-]+))*)", first)
    location = _clean(place.group(1)) if place else ""

    best, best_score = "", -1.0
    for match in proper.finditer(first):
        words = match.group().split()
        while words and words[0].lower().strip("'’") in OPENERS and not (words[0] == "The" and len(words) > 1):
            words.pop(0)
        name = _clean_name(" ".join(words))
        if not name or name == location:
            continue
        after, before = first[match.end() : match.end() + 14], first[: match.start()]
        score = min(len(words), 4) - match.start() / 80
        score += 2.5 if re.match(r"\s*(?:,|is\b|\(|offers|serves|brings|has\b|stands|delivers|features)", after) else 0
        score += 1.5 if re.search(r"(?:\bat|called|named|visit|:|,)\s*$", before) else 0
        score -= 2 if re.search(r"\b(?:in|near|of|from)\s*$", before) else 0
        score -= 2 if re.fullmatch(CUISINES, name, flags=re.I) else 0
        if score > best_score:
            best, best_score = name, score
    return best, location


def _clean_name(name: str) -> str:
    return re.sub(r"['’]s$", "", name.strip(" ,;:."))


def _venue(text: str) -> str:
    pattern = rf"\b((?:(?:{MANNERS})[\s,]+(?:and\s+)?)*(?:(?:[\w-]+)\s+)?(?:{VENUES}))\b"
    found = [m.group(1) for m in re.finditer(pattern, text, flags=re.I)]
    if not found:
        return "restaurant"
    generic = re.compile(r"(?:restaurant|kitchen|dining room|bar|spot|market)$", re.I)
    found.sort(key=lambda phrase: (bool(generic.search(phrase)), -len(phrase.split())))
    return _clean(found[0])


def _cuisine(text: str) -> str:
    chain = rf"\b((?:(?:[\w]+-inspired|modern|classic|traditional|authentic|coastal|contemporary|regional)\s+)?(?:{CUISINES})(?:(?:-inspired|-style)?[\s-]+(?:and\s+)?(?:{CUISINES}|cuisine|cooking|fare|food|dishes|classics|flavors|grill|small plates))*)\b"
    found = [m.group(1) for m in re.finditer(chain, text)]
    return _clean(max(found, key=len)) if found else "not specified"


def _signatures(text: str) -> List[str]:
    for match in re.finditer(rf"\b(?:{SIGNATURE_CUES})\b", text, flags=re.I):
        rest = re.split(r"[.;!?]|\s(?:while|but|though|although|served in|set in|in a|with a)\s", text[match.end() :], maxsplit=1)[0]
        parts = [_clean(p) for p in re.split(r",\s*(?:and\s+)?|\s+and\s+(?=(?:a|an|the|its|their)\s)|\s+or\s+", rest)]
        parts = [p for p in parts if 1 < len(p.split()) <= 9 and not re.search(rf"\b(?:{MOOD_WORDS})\b", p, flags=re.I)]
        if parts:
            return parts[:5]
    return []


def _mood(text: str) -> Optional[str]:
    before = re.search(rf"((?:[\w'’-]+,?\s+(?:and\s+)?){{1,3}}(?:{MOOD_WORDS}))\b", text, flags=re.I)
    after = re.search(rf"(?:{MOOD_WORDS})\s+is\s+([^.,;]+)", text, flags=re.I)
    phrase = after.group(1) if after else before.group(1) if before else None
    return _clean(phrase) if phrase else None


def _setting(text: str) -> str:
    clauses = [c for s in _sentences(text) for c in re.split(r",\s+(?=with|where|set|featuring|offering)|;\s+", s)]
    score = lambda clause: len(re.findall(rf"\b(?:{SETTING_WORDS})\b", clause, flags=re.I))
    best = max(clauses, key=score, default="")
    return _clean(best)[:200] if score(best) else "not described"


def _complaints(text: str) -> List[str]:
    found = []
    for sentence in _sentences(text):
        match = re.search(rf"\b(?:{COMPLAINT_CUES})\b[:,]?\s*(.+)", sentence, flags=re.I)
        if match and re.search(
            r"slow|wait|line|nois|loud|crowd|park|pric|expens|small|limited|cramped|brusque|rude|"
            r"inconsisten|sell out|sold out|reserv|dated|tight|long|bland|greasy|salty|dim|dark|busy|"
            r"hard|difficult|steep|uneven|lack|cash|closed|hectic|rush|service",
            match.group(1), flags=re.I,
        ):
            found.append(_clean(match.group(1)))
    return found[:4]


def read_without_ai(description: str) -> Restaurant:
    """Fill in a card using rules only. Boxes it cannot fill say so instead of guessing."""
    text = re.sub(r"\s+", " ", description or "").strip()
    name, location = _name_and_location(text)
    return Restaurant(
        name=name or "Unnamed restaurant",
        location=location or "not specified",
        type=_venue(text),
        food_style=_cuisine(text),
        rating=_rating(text),
        price_range=_price(text),
        signatures=_signatures(text),
        vibe=_mood(text),
        environment=_setting(text),
        shortcomings=_complaints(text),
    )
