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
    "gastropub|brewpub|brewery|pub|tavern|taverna|diner|cafe|café|coffeehouse|coffee shop|bakery|patisserie|"
    "creamery|deli|delicatessen|food truck|food hall|noodle bar|noodle house|noodle shop|ramen bar|"
    "ramen shop|ramen den|sushi bar|sushi counter|oyster bar|raw bar|wine bar|tapas bar|cocktail bar|juice bar|"
    "soup bar|izakaya|omakase|cantina|rotisserie|crab shack|seafood shack|shack|grill|grille|tearoom|tea room|"
    "tea house|teahouse|dim sum house|dim sum parlor|barbecue joint|burger joint|joint|eatery|canteen|cafeteria|"
    "supper club|speakeasy|lounge|parlor|parlour|market|restaurant|kitchen|tasting room|dining room|beer hall|"
    "beer garden|dhaba|tiffin room|counter|stand|stall|truck|loft|boutique|establishment|hotspot|hideaway|institution|house|"
    "pit|hall|room|den|haven|sanctuary|retreat|staple|bar|spot|place"
)
MANNERS = (
    "casual|upscale|cozy|cosy|elegant|rustic|modern|contemporary|intimate|family-run|family-owned|"
    "family-friendly|fine-dining|fine dining|high-end|fast-casual|hip|trendy|classic|historic|vintage|"
    "retro|sleek|chic|lively|quaint|refined|romantic|neighborhood|beachfront|waterfront|rooftop|cheerful|"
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
    "Pan-Asian|Asian|German|Austrian|Polish|Russian|Ukrainian|Scandinavian|Nordic|Danish|British|Irish|"
    "Himalayan|Levantine|Latin|Iberian|Bavarian|Alpine|Californian-Mexican|Dim Sum|Sushi|Ramen|Pizza|BBQ|"
    "Brunch|Breakfast|Bakery|Steak|Oyster|Noodle|Tapas|Fried Chicken|Burger"
)
MOODS = (
    "cozy|cosy|romantic|intimate|lively|quiet|peaceful|relaxed|laid-back|cheerful|charming|buzzing|bustling|elegant|"
    "rustic|casual|trendy|homely|homey|welcoming|calm|festive|old-school|family-friendly"
)
PRAISE = (
    r"great|good|amazing|delicious|fantastic|incredible|excellent|best|superb|wonderful|lovely|awesome|tasty|perfect|"
    r"heavenly|divine|outstanding|unbeatable|fluffy|crispy|to die for|out of this world|the stars?|a must|must-tr(?:y|ies)"
)
BELONG_TOGETHER = (  # dishes with an "and" inside
    r"(?:mac|macaroni|ham|steak|surf|fish|bangers|biscuits|chicken|shrimp|rice|beans|cookies|sweet|salt|bread|half|"
    r"sausage|oil|lox|eggs|pork|peanut butter|franks) and (?:cheese|eggs|turf|chips|mash|gravy|waffles|grits|beans|rice|"
    r"cream|sour|pepper|butter|half|peppers|vinegar|bagels|bacon|jelly|ale)"
)
SIGNATURE_CUES = (  # strongest hints first
    r"(?:best |well |widely )?known for|famous for|famed for|celebrated for|renowned for|loved for|beloved for|"
    r"acclaimed for|praised for|specializ(?:es|ing) in|signature (?:dish|dishes|items?|plates?) (?:include|are|is|like|such as)|"
    r"signatures? (?:include|are|is)|specialt(?:y|ies) (?:include|are|is)|swear by|line up for|come for|return for|flock for|"
    r"(?:people|everyone|locals|regulars|we|i|kids) loved? (?:the|their|its)",
    r"must-(?:try|order|have)s?(?: dishes?)?(?: include| are| is|:)?|don't miss|do not miss|"
    r"(?:standouts?|highlights?|favorites?|star of the menu) (?:include|are|is|like)|(?:be sure to |make sure to )?(?:try|order)|"
    r"go-to for|(?:the )?place for|excels? (?:at|in)|focus(?:es)? on|pairs|dishes? like|plates? of|bowls? of|menu of",
    r"serving|serves|features|featuring|boasts|offers|offering|delivers|delivering|with (?:its|their)",
)
NOT_A_DISH = (
    r"environment|aesthetic|furniture|accents|lighting|experience|menu|service|rating|craft|commitment|selection|crowd|vibes?|"
    r"staff|place|spot|point|time|prices?|value|food|morning|evening|night|day|weekend|sessions?|stream|lights?|people|"
    r"everything|it|we|they|this|that|is|are|served|above|below|\d+"
)
DISH_ENDS = (  # words after which the dishes are over and something else begins
    r"[.;!?]|,?\s(?:while|but|though|although|where|which|that|served|serving|set|eaten|enjoyed|providing|offering|creating|"
    r"making|bringing|all|amid|amidst|alongside|against|surrounded|inside|under|beneath|overlooking|in an?|in the|in its|"
    r"at an?|on an?|with an?|with views|for an?|to a|as)\s"
)
GRUMBLE_AHEAD = (  # after these words, even a mild remark is a complaint
    r"however|unfortunately|sadly|be warned|(?:the )?(?:only |one |main )?(?:downside|drawback|catch|issue|complaint|gripe)s?"
    r"(?:\s+(?:is|are|was)(?: that)?)?"
)
MILDLY_PUT = r"can (?:get|be|feel|become)|might|may|tends? to|a bit|a little|quite|rather|slightly|kinda|kind of|somewhat|pretty|always|expect|gets?|very|too"
COULD_BE_BETTER = (
    r"slow|wait\w*|lines?|queues?|loud|crowd\w*|parking|prices?|pricey|expensive|small|limited|brusque|inconsistent|sells? out|"
    r"sold out|reserv\w+|dated|tight|salty|dim|dark|busy|hard|difficult|steep|uneven|lacks?|cash|closed|hectic|smoky|higher|"
    r"service|noise|weeks (?:ahead|in advance)"
)
PLAINLY_BAD = (  # these are a complaint all by themselves
    r"painful(?:ly)?|too (?:loud|slow|small|salty|dark|crowded|expensive|hot|cold|sweet|long)|nightmare|headache|"
    r"rude|cramped|overpriced|disappoint\w*|terribl[ey]|awful\w*|horribl[ey]|bland|dirty|deafening|noisy|overcrowded|"
    r"long (?:waits?|lines?|queues?)|slow service|service (?:is|was) slow|no parking|understaffed|stale|soggy|greasy|undercooked|"
    r"expensive night out|always (?:crowded|packed|full)|cash only|no (?:ac|a/c|air conditioning|toilets?)|waited (?:\d+|an hour|forever|ages)|"
    r"hard to (?:find|park)|pricey|cold and|(?:lines?|queues?|waits?) (?:is|are|was|were) (?:always |very |too |so |really )?long"
)
SETTING_WORDS = (
    r"patio|garden|courtyard|terrace|deck|rooftop|view|views|overlook\w*|dining room|interior|decor|"
    r"décor|booths?|counter|open kitchen|barn|warehouse|cottage|bungalow|pier|beach|waterfront|harbor|"
    r"ocean|vineyard|fireplace|candle\w*|murals?|brick|wood\w*|outdoor|open-air|alfresco|seating|space|"
    r"setting|tables?|walls?|windows?"
)
MOOD_WORDS = r"vibe|energy|atmosphere|ambiance|ambience|mood|feel|aura|charm|spirit"
SMALL = "of|the|de|la|le|del|di|da|do|dos|du|el|al|il|los|las|les|and|&|y|e|at|on|by|n'"
OPENERS = set(
    "a an the in at on for from with if when while where nestled tucked located situated set perched "
    "hidden step head visit discover welcome experience there this these few just whether known famous "
    "located one don't expect prices guests diners regulars its it's we i you my our they he she me us last "
    "yesterday today tonight great lovely amazing best good nice really very so went had ate".split()
)


def _sentences(text: str) -> List[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])(?<!\bSt\.)\s+(?=[A-Z\d$\"“])", text) if s.strip()]


def _clean(phrase: str) -> str:
    lead = r"^(?:\$+\s*)?(?:(?:and|or|the|an?(?! (?:bit|little)\b)|its|their|our|both|with|like|such as|best)\s+)+"
    return re.sub(lead, "", phrase.strip(" ,;:.-–—"), flags=re.I).strip(" ,;:.\"“”!")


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
    if not re.search(r"[A-Z]", text[:60]):  # typed without capitals: "joe's diner in new york has great burgers"
        typed = re.match(r"(?:we |i )?(?:love |loved |visited |tried |went to |ate at )?(?:the )?([\w'’& ]{2,40}?) (?:in|at|near) "
                         r"([a-z ]{3,25}?)(?=\s+(?:is|has|was|serves|offers|does|for)\b|[,.!]|$)", text)
        if typed:
            capitals = lambda words: " ".join(w[:1].upper() + w[1:] for w in words.split())
            return capitals(typed.group(1)), capitals(typed.group(2))
    town_first = re.match(r"([A-Z]\w+)['’]s\s+((?:Cafe|Café|Restaurant|Bar|Bistro|Hotel|Chez|The|La|Le|El|Casa)\s(?:[A-Z][\w'’-]+\s?)+)", text)
    if town_first:  # "Mumbai's Cafe Madras"
        return town_first.group(2).strip(), town_first.group(1)

    proper = re.compile(
        r"(?:[A-Z][\w'’&-]*|\d+\s+[A-Z][\w'’&-]*)(?:\s+(?:(?:" + SMALL + r"|\+)\s+)*(?:[A-Z0-9][\w'’&-]*|&))*"
    )
    first = " ".join(_sentences(text)[:2])
    word = r"(?:St\.|[A-Z][\w'’-]+)"
    place = re.search(rf"\b(?:in|near|outside|from|of)\s+((?:the\s+)?{word}(?:\s+{word})*)", first)
    location = _clean(place.group(1)) if place else ""
    if not place:  # "Blue Door Cafe, Seattle. Lovely view..."
        address = re.match(rf"[^,.]{{3,40}},\s+({word}(?:\s+{word})*)\s*[.,!]", first)
        location = address.group(1) if address else ""

    best, best_score = "", -1.0
    for match in proper.finditer(first):
        words = re.sub(r"^(?:(?:Dinner|Lunch|Breakfast|Brunch|Supper|Drinks) at|(?:Stopped|Dropped|Popped) by) ", "", match.group()).split()
        while words and words[0].lower().strip("'’") in OPENERS and not (words[0] == "The" and len(words) > 1):
            words.pop(0)
        name = _clean_name(" ".join(words), first[match.end():])
        if not name or name in location or location and name.removeprefix("The ") in location:
            continue
        after, before = first[match.end() : match.end() + 14], first[: match.start()]
        score = min(len(words), 4) - match.start() / 80
        score += 2.5 if re.match(r"\s*(?:,|is\b|in\b|\(|offers|serves|brings|has\b|stands|delivers|features)", after) else 0
        score += 1.5 if re.search(r"(?:\bat|\bto|\bby|called|named|visit(?:ed)?|tried|love|:|,)\s*$", before) else 0
        score -= 2 if re.search(r"\b(?:in|near|of|from)\s*$", before) else 0
        score -= 2 if re.fullmatch(CUISINES, name, flags=re.I) else 0
        if score > best_score:
            best, best_score = name, score
    return best, location


def _clean_name(name: str, what_follows: str) -> str:
    """"Tony's is lovely" keeps its 's, "Tony's pizza is lovely" is about Tony."""
    belongs = re.match(r"\s+(?!is\b|in\b|on\b|at\b|has\b|and\b|serves|offers|was\b|near\b)[a-z]", what_follows)
    name = name.strip(" ,;:.")
    return re.sub(r"['’]s$", "", name) if belongs else name


def _introduction(text: str):
    """Many descriptions open with "X is a relaxed and hip German beer hall that...". Split that
    phrase into its mood ("relaxed and hip") and its kind of place ("German beer hall")."""
    word = r"[\w'’éñ&-]+"
    match = re.search(rf"\b(?:is|as|remains|feels like|stands as)\s+(?:an?|the)\s+((?:{word},?\s+){{0,7}}?(?:{VENUES}))\b(?![\s-]+(?:{VENUES})\b)", text, flags=re.I)
    if not match:
        return None, None
    phrase = match.group(1)
    mood = re.match(rf"({word}(?:,\s*{word})*,?\s+and\s+{word}|{word},\s*{word})\s+(?=\S)", phrase)
    if mood and not re.search(rf"\b(?:{CUISINES})\b", mood.group(1)):
        return _clean(mood.group(1)), _clean(phrase[mood.end():])
    lead = re.match(rf"({MANNERS})\s+", phrase, flags=re.I)
    return (lead.group(1) if lead else None), _clean(phrase)


def _venue(text: str) -> str:
    _, kind = _introduction(text)
    if kind:
        return kind
    pattern = rf"\b((?:(?:{MANNERS})[\s,]+(?:and\s+)?)*(?:[\w'’-]+\s+)?(?:{VENUES}))\b"
    a_name = rf"^(?!(?:{CUISINES})\b)\S*[A-Z'’]\S*\s+(?=\S+$)"  # "Luna Bar" is a name, "Mexican cafe" is not
    found = [re.sub(rf"{a_name}|^(?:(?:an?|the|my|our|this|that|favou?rite|best|great|good|nice|lovely)\s+)+", "", m.group(1))
             for m in re.finditer(pattern, text, flags=re.I)]
    if not found:
        return "restaurant"
    generic = re.compile(r"(?:restaurant|kitchen|dining room|room|house|hall|counter|stand|bar|spot|place|market)$", re.I)
    found.sort(key=lambda phrase: (bool(generic.search(phrase)), -len(phrase.split())))
    return _clean(found[0]) if " " in found[0] else found[0].lower()


def _cuisine(text: str) -> str:
    chain = rf"\b((?:(?:[\w]+-inspired|modern|classic|traditional|authentic|coastal|contemporary|regional)\s+)?(?:{CUISINES})(?:(?:-inspired|-style)?[\s-]+(?:and\s+)?(?:{CUISINES}|cuisine|cooking|fare|food|dishes|classics|flavors|grill|small plates))*)\b"
    _, kind = _introduction(text)
    for source in (kind or "", text):  # the opening sentence is the best place to look
        found = [m.group(1) for m in re.finditer(chain, source, flags=re.I)]
        if found:
            return _clean(max(found, key=len))
    return "not specified"


def _signatures(text: str) -> List[str]:
    text = re.sub(r"\b\d(?:\.\d+)?\s*/\s*5\b", "", text)
    for cues in SIGNATURE_CUES:
        lists = [_dishes(text[match.end() :]) for match in re.finditer(rf"\b(?:{cues})\b", text, flags=re.I)]
        if any(lists):
            return max(lists, key=len)
    # Nobody says "known for", so look for praise: "great burgers and fries", "the butter chicken is delicious"
    found = []
    for match in re.finditer(rf"\b(?i:{PRAISE})\s+(?=[a-z])(?!(?:but|and|or|for|at|with|in|to|as|on|if|when|the|it|too|enough|than)\b)", text):
        found += _dishes(re.split(r",\s+(?:I|it|we|but|the)\b|\s+(?:in|at|near|from)\s|[$\d]", text[match.end() :])[0])
    for match in re.finditer(rf"([^.,;!?]+?)\s+(?:at [A-Z][\w'’]+\s+)?(?:is|are|was|were)\s+(?:(?:so|really|very|just|absolutely|simply|the)\s+)?(?:{PRAISE})\b", text):
        found += _dishes(re.sub(r"^.*\b(?:but|while|and the|and their)\s", "", match.group(1)))
    return list(dict.fromkeys(found))[:5]


def _dishes(rest: str) -> List[str]:
    """The list of dishes at the start of a piece of text, one by one."""
    rest = re.split(DISH_ENDS, re.sub(r"\s*[—–]\s*(?=served\b)", ", ", rest), maxsplit=1, flags=re.I)[0]
    rest = re.sub(r"^\s*\w+[—–]", "", rest)  # "classics—creamed spinach, prime rib"
    rest = re.sub(rf"\b{BELONG_TOGETHER}\b", lambda pair: pair.group().replace(" and ", "\0"), rest, flags=re.I)
    last_and = r"\s+and\s+(?!\w+$)" if re.search(r"\b(?:with|in|of)\b", rest) else r"\s+and\s+"
    parts = [_clean(p.replace("\0", " and ")) for p in re.split(rf",\s*(?:and\s+)?|{last_and}|\s+or\s+", rest)]
    parts = [re.sub(r"^(?:great|good|amazing|delicious|fantastic|incredible|excellent|superb|wonderful|lovely|awesome|tasty)\s+", "", p) for p in parts]
    return [p for p in parts if 1 <= len(p.split()) <= 9 and len(p) > 3
            and not re.search(rf"(?<![\w-])(?:{MOOD_WORDS}|{SETTING_WORDS}|{NOT_A_DISH})(?![\w-])", p, flags=re.I)][:5]


def _mood(text: str) -> Optional[str]:
    mood, _ = _introduction(text)
    if mood:
        return mood
    after = re.search(rf"\b(?:{MOOD_WORDS})\s+is\s+([^.,;]+)", text, flags=re.I)
    before = re.search(rf"\b((?:[\w'’-]+,\s+)?(?:[\w'’-]+\s+and\s+)?[\w'’-]+)\s+(?:{MOOD_WORDS})\b", text, flags=re.I)
    phrase = after.group(1) if after else before.group(1) if before else ""
    phrase = re.sub(r"^(?:an?|the|its|their|with|for|of|that|this|and|communal|overall)\s+", "", _clean(phrase), flags=re.I)
    if len(phrase) > 3 and phrase.lower() not in OPENERS:
        return phrase
    word = re.search(rf"\b(?:{MOODS})\b(?! and\b)", text, flags=re.I)
    return word.group().lower() if word else None


def _setting(text: str) -> str:
    """The clause with the most words about walls, windows, views and gardens."""
    clauses = [c for sentence in _sentences(text) for c in re.split(r"[,;]\s+", sentence) if "/5" not in c]
    lead = re.compile(
        r"^(?:(?:all|and|perfectly|providing|offering|boasting|featuring|creating|bringing|served|set|enjoyed|eaten|housed|"
        r"located|perched|nestled|tucked|while|where|with|in|on|at|it|is|has|its|their|the|a|an|space|interior|environment|features|feels like)\s+)+", re.I)
    score = lambda clause: len(re.findall(rf"\b(?:{SETTING_WORDS})\b", clause, flags=re.I))
    best = max(clauses, key=score, default="")
    if not score(best):
        return "not described"
    best = re.sub(rf"^.*\b(?:{VENUES})(?:\s+(?:in|near|on)\s+[\w'’ -]+?)?\s+with\s+(?=(?:an?|the|its)\s)", "", best, flags=re.I)  # "a vegan cafe with a garden"
    trimmed = lead.sub("", _clean(best))
    return (trimmed or _clean(best))[:200]


def _complaints(text: str) -> List[str]:
    has = lambda words, clause: re.search(rf"\b(?:{words})\b", clause, flags=re.I)
    found = []
    for sentence in _sentences(text):
        grumbling = False
        for clause in re.split(r"[,;:]\s+|\s+(?=(?:but|though|although|yet)\b)", sentence):
            grumbling = grumbling or bool(has(GRUMBLE_AHEAD, clause))
            introduces = has(rf"is an? .*(?:{VENUES})", clause)  # "is a very small seafood shack" is no complaint
            mild = (grumbling or has(MILDLY_PUT, clause)) and has(COULD_BE_BETTER, clause) and not introduces
            if mild or has(PLAINLY_BAD, clause):
                opener = rf"^(?:{GRUMBLE_AHEAD}|and|while|but|though|although|yet)\b[,:]?\s*"
                found.append(_clean(re.sub(opener, "", clause.strip(), flags=re.I)))
    return [c for c in found if 0 < len(c.split()) <= 16][:4]  # longer ones are introductions


def read_without_ai(description: str) -> Restaurant:
    """Fill in a card using rules only. Boxes it cannot fill say so instead of guessing."""
    text = re.sub(r"\s+", " ", description or "").strip()
    name, location = _name_and_location(text)
    about = text.replace(name, "It") if name else text  # "Harbor Grill" has no view of a harbor
    food = _cuisine(about)
    return Restaurant(
        name=name or "Unnamed restaurant",
        location=location or "not specified",
        type=_venue(text),
        food_style=food if food != "not specified" else _cuisine(text),
        rating=_rating(text),
        price_range=_price(text),
        signatures=_signatures(text),
        vibe=_mood(text),
        environment=_setting(about),
        shortcomings=_complaints(text),
    )
