"""Prepare the website's data from the finished course files.

    python scripts/build_site_data.py                       refresh the data files
    python scripts/build_site_data.py --photos FOLDER       also shrink the photos for the web

FOLDER holds synthetic_recipe_images/ (from Lab 2) and visits/ (the diners' photos).
Everything on the website comes from here, so no number on a page is typed in by hand.
"""

from __future__ import annotations

import argparse
import ast
import json
import math
import re
import shutil
import sys
import unittest
from collections import Counter, defaultdict
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from connoisseur.evidence import check_card, count_statuses, findings_to_dict  # noqa: E402
from scripts.prepare_map import to_map  # noqa: E402

DATA, SITE = ROOT / "data", ROOT / "site"
ADDRESS = "https://connoisseur-companion-n14n.onrender.com"
REPOSITORY = "https://github.com/SamarthKamat/Big_Project"
BRANCH = "claude/gifted-clarke-hk5a1l"  # where the finished work is; change to "main" after merging
CODE = REPOSITORY if BRANCH == "main" else f"{REPOSITORY}/tree/{BRANCH}"
CLONE = f"git clone {'' if BRANCH == 'main' else f'-b {BRANCH} '}{REPOSITORY}"
FIELDS = ("name", "location", "type", "food_style", "rating", "price_range",
          "signatures", "vibe", "environment", "shortcomings")
AREAS = (  # name, west, south, east, north; the first match wins
    ("Los Angeles area", -119.0, 33.65, -117.65, 34.45),
    ("Orange County", -118.2, 33.3, -117.4, 33.95),
    ("San Diego area", -117.7, 32.4, -116.5, 33.3),
    ("Desert & Inland", -117.65, 32.4, -114.0, 35.5),
    ("San Francisco Bay Area", -122.8, 36.95, -121.6, 38.05),
    ("Central Coast", -122.1, 34.0, -119.0, 36.95),
    ("Wine Country & North Coast", -124.6, 38.05, -122.2, 42.1),
    ("Sacramento, Sierra & North", -122.2, 36.95, -118.0, 42.1),
)


def load(name: str):
    return json.loads((DATA / name).read_text("utf-8"))


def save(name: str, content) -> None:
    target = SITE / "data" / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(content, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  {name:<20} {target.stat().st_size // 1024} KB")


def paragraphs() -> list:
    """The original descriptions, without the ** marks that some of them carry."""
    text = (DATA / "raw" / "California-Culinary-Map.txt").read_text("utf-8")
    return [re.sub(r"\s+", " ", p.replace("**", "")).strip() for p in text.split("\n\n")[1:]]


def area_of(lat: float, lng: float) -> str:
    return next((name for name, w, s, e, n in AREAS if w <= lng <= e and s <= lat <= n), "Elsewhere")


def restaurants_for_site(cards: list, log: dict, places: dict) -> tuple:
    corrected = defaultdict(list)
    for fix in log["number_fixes"]:
        corrected[1000000 + fix["restaurant"]].append(
            {"field": fix["field"], "ai": fix["ai_wrote"]})
    for look in log["second_looks"]:
        if look["accepted"]:
            corrected[1000000 + look["restaurant"]].append(
                {"field": look["field"], "ai": look["ai_wrote"], "again": True})
    neighbours, statuses, rows = defaultdict(int), Counter(), []
    for card, text in zip(cards, paragraphs()):
        facts = {field: card[field] for field in FIELDS}
        findings = check_card(text, facts)
        statuses.update(count_statuses(findings))
        place = places[card["location"]]
        x, y = to_map(place["lng"], place["lat"])
        # Restaurants in the same neighbourhood share one position, so fan them out like seeds.
        spot = (x, y)
        n = neighbours[spot]
        neighbours[spot] += 1
        x, y = x + 0.75 * math.sqrt(n) * math.cos(2.4 * n), y + 0.75 * math.sqrt(n) * math.sin(2.4 * n)
        rows.append({
            "id": card["itemId"], "text": text, "card": facts,
            "findings": {
                name: [[f["status"], f["spans"]] for f in found] if isinstance(found, list)
                else [[found["status"], found["spans"]]]
                for name, found in findings_to_dict(findings).items()
            },
            "corrected": corrected.get(card["itemId"], []),
            "area": area_of(place["lat"], place["lng"]), "x": round(x, 2), "y": round(y, 2),
        })
    return rows, statuses


WORD = r"[^\W\d_]+(?:-[^\W\d_]+)*"
TASTE = re.compile(r"\b(delicious|tasty|flavou?rful|aromatic|fragrant|savou?ry|appetizing|mouth-?watering)\b", re.I)  # nobody can see these
FILLER = set("""accompanied accompaniments across adding additional against alongside among appeal appear appearance appearing appears
    arranged around artfully atop background base been beside between both center complete completes components consistency contain
    containing contains contrast contrasting contrasts cooked cooking creating customizable dish distinct each edge edges emphasizing enhancing enjoyed evenly extra
    featuring features filled finely fresh freshly from garnish garnished garnishes generous generously gently have holding holds
    homemade indicating ingredients into inviting just large likely main meal meant more nearby neatly nestled others over overall
    pieces placed prepared preparation presentation presented ready rest resting rests retain retaining scattered seasoned seasoning
    served serving setup several show showing shows side sides sits slight slightly small some suggest suggesting suggests surface
    surfaces surrounded surrounding texture textured textures that their them they throughout topped under used visible visual
    well-cooked well-seasoned which while whole with within""".split())


def only_seen(recipe: dict) -> list:
    """The words about the look of a dish that its recipe never uses."""
    written = " ".join([recipe["name"], recipe["cuisine"], *recipe["ingredients"], *recipe["directions"]]).lower()
    words = {w for w in re.findall(WORD, recipe["image_description"].lower()) if len(w) > 3 and w not in FILLER and not TASTE.search(w)}
    return sorted(w for w in words if re.sub(r"(es|s|ed|ing)$", "", w) not in written)


def recipes_for_site(recipes: list) -> list:
    return [{**{k: r[k] for k in ("id", "name", "cuisine", "servings", "total_time", "ingredients", "directions")},
             "photo": f"photos/recipe-{r['id']}.webp", "description": r["image_description"], "only_seen": only_seen(r)} for r in recipes]


def visits_for_site(reviews: list, cards: list) -> list:
    names = {c["itemId"]: c["name"] for c in cards}
    visits = []
    for review in reviews:
        photos = [f"photos/visit-{review['reviewId']}-{k}.webp" for k in range(len(ast.literal_eval(review["images"])))]
        visits.append({"id": review["reviewId"], "restaurant": review["itemId"], "name": names[review["itemId"]],
                       "title": review["title"], "text": review["text"], "date": review["date"],
                       "rating": review["rating"], "photos": photos, "captions": review["image_captions"]})
    return visits


# -- the parts of the pages that depend on the data ----------------------------------------------

LABELS = dict(zip(FIELDS, ("Name", "Where it is", "Kind of place", "Food", "Rating", "Price",
                           "Famous for", "Mood", "Setting", "Complaints")))
FOOT = """<footer class="foot">
  <div><h2>About this site</h2>
    <p>A course project built on three hands-on labs from IBM Skills Network by <a href="https://www.linkedin.com/in/jianping-ye/">Jianping Ye</a>, used under the Apache 2.0 licence.</p>
    <p>The restaurants, reviews and photos are practice data. Please do not set off for dinner.</p>
    <p>Place positions © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>. County outlines from the US Census Bureau.</p></div>
  <div><h2>The completed labs</h2><ul>
    <li><a href="notebooks/lab-1.html">Lab 1: text to tidy records</a></li>
    <li><a href="notebooks/lab-2.html">Lab 2: photos to words</a></li>
    <li><a href="notebooks/lab-3.html">Lab 3: the front desk</a></li></ul></div>
  <div><h2>Find out more</h2><ul>
    <li><a href="guide.html">The plain-English guide</a></li>
    <li><a href="guide.html#words">Words you may hear</a></li>
    <li><a href="https://github.com/SamarthKamat/Big_Project">The code on GitHub</a></li></ul></div>
</footer>"""


def shown(field: str, value) -> str:
    if isinstance(value, list):
        return ", ".join(value) or "none mentioned"
    if value is None:
        return "not mentioned"
    return {"rating": f"{value} out of 5", "price_range": "$" * value if field == "price_range" else ""}.get(field, str(value))


def opening_example(r: dict) -> str:
    """The first restaurant as finished HTML, so the opening picture is there before any script runs."""
    spans = sorted((a, b, field) for field, found in r["findings"].items() for _, places in found for a, b in places)
    turn = {}  # the order in which the highlighter reaches each box
    pieces, at = [], 0
    for i, (a, b, field) in enumerate(spans):
        turn.setdefault(field, i)
        pieces += [escape(r["text"][at:a]), f'<mark data-f="{field}" data-all="{field}" style="--i:{i}">{escape(r["text"][a:b])}</mark>']
        at = b
    pieces.append(escape(r["text"][at:]))
    fixed = {c["field"]: c for c in r["corrected"]}
    rows = []
    for field in FIELDS:
        text = escape(shown(field, r["card"][field]))
        attributes = f'data-f="{field}"' + (
            f' class="pick" style="--i:{turn[field]}"' if field in turn else f' style="--i:{len(spans)}"')
        value = f'<button type="button" aria-pressed="false">{text}</button>' if field in turn else text
        note = f'<span class="note">The AI wrote {shown(field, fixed[field]["ai"])}. Corrected.</span>' if field in fixed else ""
        empty = ' class="empty"' if text.endswith("mentioned") else ""
        rows.append(f"<div {attributes}><dt>{LABELS[field]}</dt><dd{empty}>{value}{note}</dd></div>")
    return (f'<p class="sheet lifted">{"".join(pieces)}</p>\n    <div class="index-card lifted">'
            f'<p class="card-top"><span>Card {r["id"]}</span><span>{r["area"]}</span></p>\n      <dl>'
            + "\n      ".join(rows) + "</dl></div>")


def words_only_in(caption: str, seen: list) -> str:
    """Highlight the words of a photo description that the recipe itself never uses."""
    marked = re.sub(WORD, lambda m: f"<mark>{m.group()}</mark>" if m.group().lower() in seen else m.group(), escape(caption, quote=False))
    return marked.replace("</mark> <mark>", " ")


def with_preview(html: str, page: str) -> str:
    """What a chat or social network shows when someone shares the page."""
    if "<!-- preview:start -->" not in html:
        return html
    title = re.search(r"<title>(.*?)</title>", html)[1]
    text = re.search(r'<meta name="description" content="([^"]*)"', html)[1]
    tags = f'''<meta property="og:type" content="website">
<meta property="og:site_name" content="Connoisseur Companion">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{text}">
<meta property="og:url" content="{ADDRESS}/{page}">
<meta property="og:image" content="{ADDRESS}/share.jpg">
<meta property="og:image:alt" content="A typed restaurant description next to the finished index card, with matching highlights">
<meta name="twitter:card" content="summary_large_image">'''
    return re.sub(r"<!-- preview:start -->.*?<!-- preview:end -->",
                  lambda _: f"<!-- preview:start -->\n{tags}\n<!-- preview:end -->", html, flags=re.S)


def fill_pages(restaurants: list, statuses: Counter, log: dict, recipes: list) -> None:
    """Write the numbers, the opening example and the footer into the pages."""
    facts = sum(statuses[s] for s in ("exact", "reworded", "missing"))
    share = {s: 100 * statuses[s] / facts for s in ("exact", "reworded", "missing")}
    rounded = {s: f"{v:.0f}%" if v >= 0.5 else "under 1%" for s, v in share.items()}
    run = load("run_notes.json")
    looks = log["second_looks"]
    stats = {
        "valid_first_time": len(restaurants) - len({r["restaurant"] for r in log["repairs"]}),
        "numbers_corrected": len(log["number_fixes"]),
        "restaurants_corrected": len({f["restaurant"] for f in log["number_fixes"]}),
        "entries_sent_back": len(looks), "entries_put_right": sum(look["accepted"] for look in looks),
        "examples_copied": sum(look["ai_wrote"] == "upscale steakhouse" for look in looks),
        "facts_total": f"{facts:,}", "minutes_lab_1": run["minutes_lab_1"], "minutes_lab_2": run["minutes_lab_2"],
        "exact_share": rounded["exact"], "reworded_share": rounded["reworded"], "missing_share": rounded["missing"],
        "taste_words": sum(bool(TASTE.search(r["description"])) for r in recipes),
        "tests": unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT)).countTestCases(),
    }
    star = next((r for r in recipes if r["id"] == run["photo_on_the_home_page"]), None)
    blocks = {"hero": opening_example(restaurants[0]), "foot": FOOT}
    if star:
        blocks["photo"] = (
            f'<div class="photo-proof"><img class="lifted" src="{star["photo"]}" width="720" height="720" loading="lazy" alt="{escape(star["name"])}">'
            f'<blockquote>{words_only_in(star["description"], star["only_seen"])}</blockquote></div>\n        '
            f'<figcaption class="small">{escape(star["name"])}, in the AI\'s words. The highlighted ones appear nowhere in the recipe.</figcaption>')
    for page in sorted(SITE.glob("*.html")):
        html = page.read_text("utf-8")
        for name, content in blocks.items():
            html = re.sub(rf"(<!-- {name}:start -->).*?(\s*<!-- {name}:end -->)",
                          lambda m: f"{m[1]}\n    {content}{m[2]}", html, flags=re.S)
        for name, value in stats.items():
            html = re.sub(rf'(data-stat="{name}">)[^<]*', lambda m: f"{m[1]}{value}", html)
        for name, value in share.items():
            html = re.sub(rf'data-stat-width="{name}"(?: style="[^"]*")?', f'data-stat-width="{name}" style="flex:{value:.2f}"', html)
        label = f'Word for word in the text {rounded["exact"]}, in other words {rounded["reworded"]}, not found {rounded["missing"]}'
        html = re.sub(r'aria-label="[^"]*"( data-stat-label="facts_label")', lambda m: f'aria-label="{label}"{m[1]}', html)
        html = re.sub(rf'href="{REPOSITORY}[^"]*"', f'href="{CODE}"', html)
        html = re.sub(r"git clone .*", CLONE, html)
        html = with_preview(html, "" if page.name == "index.html" else page.name)
        page.write_text(html, encoding="utf-8")
    print("  pages filled in:", stats)


def shrink_photos(folder: Path) -> None:
    from PIL import Image

    def shrink(source: Path, target: Path, size: int) -> None:
        photo = Image.open(source).convert("RGB")
        photo.thumbnail((size, size), Image.LANCZOS)
        photo.save(target, "WEBP", quality=74, method=6)

    (SITE / "photos").mkdir(parents=True, exist_ok=True)
    for source in sorted((folder / "synthetic_recipe_images").glob("recipe*.png")):
        shrink(source, SITE / "photos" / f"recipe-{source.stem.removeprefix('recipe')}.webp", 720)
    for source in sorted((folder / "visits").glob("*.png")):
        shrink(source, SITE / "photos" / f"visit-{source.stem.replace('_', '-')}.webp", 960)
    print(f"  {len(list((SITE / 'photos').glob('*.webp')))} photos ready")


def main() -> None:
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("--photos", type=Path, help="folder with the original photos")
    photos = options.parse_args().photos

    cards, log = load("structured_restaurant_data.json"), load("structuring_log.json")
    restaurants, statuses = restaurants_for_site(cards, log, load("places.json"))
    save("restaurants.json", restaurants)
    recipes = recipes_for_site(load("augmented_food_recipe.json"))
    save("recipes.json", recipes)
    save("visits.json", visits_for_site(load("augmented_user_review.json"), cards))
    shutil.copy(DATA / "california-map.json", SITE / "data" / "california-map.json")
    (SITE / "files").mkdir(exist_ok=True)
    for name in ("structured_restaurant_data.json", "augmented_food_recipe.json", "augmented_user_review.json"):
        shutil.copy(DATA / name, SITE / "files" / name)
    fill_pages(restaurants, statuses, log, recipes)
    print("Facts checked:", dict(statuses), "| numbers corrected:", len(log["number_fixes"]),
          "| entries sent back:", len(log["second_looks"]),
          "| forms repaired:", len({r["restaurant"] for r in log["repairs"]}))
    print("Areas:", dict(Counter(r["area"] for r in restaurants)))
    if photos:
        shrink_photos(photos)


if __name__ == "__main__":
    main()
