"""Is the finished data complete, and does it still agree with the original files from the course?"""

import ast
import json
import re
import unittest
from pathlib import Path

from connoisseur.schema import Restaurant

DATA = Path(__file__).resolve().parent.parent / "data"


def load(name):
    return json.loads((DATA / name).read_text("utf-8"))


class TestRestaurants(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = load("structured_restaurant_data.json")
        text = (DATA / "raw" / "California-Culinary-Map.txt").read_text("utf-8")
        cls.paragraphs = text.split("\n\n")[1:]

    def test_every_paragraph_became_a_record(self):
        self.assertEqual(len(self.paragraphs), 210)
        self.assertEqual([r["itemId"] for r in self.records], list(range(1000001, 1000211)))

    def test_every_record_passes_the_inspector(self):
        for record in self.records:
            card = {k: v for k, v in record.items() if k != "itemId"}
            self.assertEqual(Restaurant.model_validate(card).model_dump(), card, record["itemId"])

    def test_numbers_match_the_text(self):
        for record, paragraph in zip(self.records, self.paragraphs):
            self.assertEqual(record["rating"], float(re.search(r"(\d(?:\.\d+)?)/5", paragraph)[1]), record["name"])
            self.assertEqual(record["price_range"], len(re.search(r"Price range: (\$+)", paragraph)[1]), record["name"])

    def test_no_example_from_the_brief_was_copied(self):
        for record, paragraph in zip(self.records, self.paragraphs):
            for example in ("upscale steakhouse", "open-air dining near the pier"):
                if example in f'{record["type"]} {record["environment"]}' and record["name"] != "Mar de Cortez":
                    self.assertIn(example, paragraph.replace("**", ""), record["name"])

    def test_every_name_appears_in_its_own_paragraph(self):
        simple = lambda s: re.sub(r"\W+", " ", s.replace("’", "'")).lower().strip()
        for record, paragraph in zip(self.records, self.paragraphs):
            self.assertIn(simple(record["name"]), simple(paragraph))


class TestPhotos(unittest.TestCase):
    def test_every_recipe_photo_is_described_and_nothing_else_changed(self):
        before, after = load("raw/Recipes.json"), load("augmented_food_recipe.json")
        self.assertEqual(len(after), 109)
        for old, new in zip(before, after):
            description = new.pop("image_description")
            self.assertGreater(len(description.split()), 12, new["name"])
            self.assertTrue(description.endswith((".", "!")), f"{new['name']}: the description breaks off")
            self.assertEqual(old, new)

    def test_every_visit_photo_is_described(self):
        before, after = load("raw/Synthetic-User-Reviews.json"), load("augmented_user_review.json")
        known = {r["itemId"] for r in load("structured_restaurant_data.json")}
        self.assertEqual(len(after), 10)
        for old, new in zip(before, after):
            captions = new.pop("image_captions")
            self.assertEqual(len(captions), len(ast.literal_eval(new["images"])))
            self.assertTrue(all(len(c.split()) > 12 for c in captions))
            self.assertIn(int(new["itemId"]), known)
            self.assertEqual(old, new)


if __name__ == "__main__":
    unittest.main()
