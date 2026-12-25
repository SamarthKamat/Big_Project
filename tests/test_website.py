"""Do the pages show the current data, and does every link lead somewhere?"""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
PAGES = sorted(SITE.glob("*.html")) + sorted((SITE / "notebooks").glob("*.html"))


def load(path):
    return json.loads(path.read_text("utf-8"))


class TestWebsite(unittest.TestCase):
    def test_every_link_and_picture_exists(self):
        self.assertGreaterEqual(len(PAGES), 8)
        for page in PAGES:
            html = page.read_text("utf-8")
            home = SITE if "<base href=" in html else page.parent
            for address in re.findall(r'\b(?:href|src)="([^"]*)"', html):
                if re.match(r"[a-z]+:|//", address) or address in ("../", "/"):
                    continue
                file, _, spot = address.split("?")[0].partition("#")
                target = home / file if file else page
                self.assertTrue(target.is_file(), f"{page.name} points to {address}")
                if spot and target.suffix == ".html" and not spot.isdigit():
                    self.assertIn(f'id="{spot}"', target.read_text("utf-8"), f"{page.name} points to {address}")

    def test_every_prepared_part_is_filled_in(self):
        for page in PAGES:
            parts = re.findall(r"<!-- (\w+):start -->(.*?)<!-- \1:end -->", page.read_text("utf-8"), flags=re.S)
            self.assertTrue(parts, page.name)
            for name, content in parts:
                self.assertGreater(len(content.strip()), 100, f"{page.name}: the part {name!r} is empty")

    def test_cards_match_the_data(self):
        shown = load(SITE / "data" / "restaurants.json")
        records = load(ROOT / "data" / "structured_restaurant_data.json")
        self.assertEqual([{"itemId": r["id"], **r["card"]} for r in shown], [dict(r) for r in records])

    def test_highlights_stay_inside_the_text(self):
        for r in load(SITE / "data" / "restaurants.json"):
            for found in r["findings"].values():
                for _, places in found:
                    for start, end in places:
                        self.assertTrue(0 <= start < end <= len(r["text"]), r["id"])

    def test_every_photo_has_its_file_and_its_words(self):
        for recipe in load(SITE / "data" / "recipes.json"):
            self.assertTrue((SITE / recipe["photo"]).is_file() and recipe["description"])
        for visit in load(SITE / "data" / "visits.json"):
            self.assertEqual(len(visit["photos"]), len(visit["captions"]))
            self.assertTrue(all((SITE / p).is_file() for p in visit["photos"]))

    def test_highlighted_words_are_really_missing_from_the_recipe(self):
        for r in load(SITE / "data" / "recipes.json"):
            recipe = " ".join([r["name"], r["cuisine"], *r["ingredients"], *r["directions"]]).lower()
            for word in r["only_seen"]:
                self.assertIn(word, r["description"].lower())
                self.assertNotRegex(recipe, rf"\b{re.escape(word)}\b", r["name"])

    def test_the_counting_examples_quote_the_ai_correctly(self):
        said = {r["id"]: r["description"] for r in load(SITE / "data" / "recipes.json")}
        examples = re.findall(r'<figure data-recipe="(\d+)">.*?<q>(.*?)</q>', (SITE / "photos.html").read_text("utf-8"), flags=re.S)
        self.assertEqual(len(examples), 3)
        for number, quote in examples:
            self.assertIn(quote, said[int(number)])

    def test_downloads_are_the_finished_files(self):
        for name in ("structured_restaurant_data.json", "augmented_food_recipe.json", "augmented_user_review.json"):
            self.assertEqual((SITE / "files" / name).read_bytes(), (ROOT / "data" / name).read_bytes(), name)

    def test_the_numbers_on_the_pages_are_current(self):
        log = load(ROOT / "data" / "structuring_log.json")
        home = (SITE / "index.html").read_text("utf-8")
        said = dict(re.findall(r'data-stat="([a-z_0-9]+)">([^<]*)', home))
        self.assertEqual(int(said["restaurants_corrected"]), len({f["restaurant"] for f in log["number_fixes"]}))
        self.assertEqual(int(said["valid_first_time"]), 210 - len({r["restaurant"] for r in log["repairs"]}))
        self.assertEqual(int(said["examples_copied"]), sum(x["ai_wrote"] == "upscale steakhouse" for x in log["second_looks"]))


if __name__ == "__main__":
    unittest.main()
