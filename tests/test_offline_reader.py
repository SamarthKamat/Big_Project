"""The built-in reader: rules only, so it must be right about the simple things and honest about the rest."""

import re
import unittest
from pathlib import Path

from connoisseur.offline_reader import read_without_ai

COURSE_FILE = Path(__file__).resolve().parent.parent / "data" / "raw" / "California-Culinary-Map.txt"


class TestOfflineReader(unittest.TestCase):
    def test_a_full_description(self):
        card = read_without_ai(
            "Tucked behind the Ferry Building in San Francisco, Kettle & Tide is a laid-back seafood shack rated 4.6/5. "
            "Regulars come for the smoked clam chowder and the brown-butter crab roll, eaten at old ship-plank tables "
            "while the fog rolls past the windows. Price range: $$")
        self.assertEqual((card.name, card.location, card.food_style), ("Kettle & Tide", "San Francisco", "seafood"))
        self.assertEqual((card.rating, card.price_range), (4.6, 2))
        self.assertEqual(card.signatures, ["smoked clam chowder", "brown-butter crab roll"])

    def test_what_is_not_mentioned_stays_empty(self):
        card = read_without_ai("Luna Verde in Fresno is a cheerful Mexican cafe known for its green chile tamales.")
        self.assertIsNone(card.rating)
        self.assertIsNone(card.price_range)
        self.assertEqual(card.shortcomings, [])
        self.assertEqual(card.environment, "not described")

    def test_everyday_sentences(self):
        card = read_without_ai("We went to Joe's Diner in Bakersfield last night. Great burgers, lovely staff. "
                               "It was a bit noisy though. 4 stars from me.")
        self.assertEqual((card.name, card.location, card.type, card.rating), ("Joe's Diner", "Bakersfield", "diner", 4.0))
        self.assertEqual(card.signatures, ["burgers"])
        self.assertEqual(read_without_ai("There is a pizza place near my house called Tony's, cheap and good.").name, "Tony's")

    def test_every_rating_and_price_in_the_course_file(self):
        for paragraph in COURSE_FILE.read_text("utf-8").replace("**", "").split("\n\n")[1:]:
            card = read_without_ai(paragraph)
            self.assertEqual(card.rating, float(re.search(r"(\d(?:\.\d+)?)/5", paragraph).group(1)), paragraph)
            self.assertEqual(card.price_range, len(re.search(r"Price range: (\$+)", paragraph).group(1)), paragraph)

    def test_nonsense_does_not_crash(self):
        for text in ("", "   ", "???", "$$$", "12345", "a" * 4000, "🍕🍕🍕"):
            self.assertTrue(read_without_ai(text).name)


class ComplaintTests(unittest.TestCase):
    def test_complaints_are_found_however_they_are_worded(self):
        start = "Harbor Hut in Ventura is a friendly seafood shack known for its fish tacos. "
        for sentence, complaint in {
            "The line at lunch is painfully slow.": "line at lunch is painfully slow",
            "The patio is lovely, but parking is a nightmare.": "parking is a nightmare",
            "However, tables are cramped and noisy.": "tables are cramped and noisy",
            "The only downside is the small portions.": "small portions",
            "While the music can get a bit loud on weekends, the staff is kind.": "music can get a bit loud on weekends",
        }.items():
            self.assertEqual(read_without_ai(start + sentence).shortcomings, [complaint])

    def test_praise_is_not_a_complaint(self):
        praise = ("Harbor Hut in Ventura is a small seafood shack with a big heart. Prices are fair, the wait is worth it, "
                  "and it isn't fancy, but the fish is as fresh as it gets.")
        self.assertEqual(read_without_ai(praise).shortcomings, [])


if __name__ == "__main__":
    unittest.main()
