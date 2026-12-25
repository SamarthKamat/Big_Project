"""The fact-checker: does it find true facts and catch invented ones?"""

import unittest

from connoisseur.evidence import check_card, count_statuses, find_phrase, find_price, find_rating
from tests.samples import CARD, PARAGRAPH


class EvidenceTests(unittest.TestCase):
    def test_every_fact_on_a_faithful_card_is_found(self):
        totals = count_statuses(check_card(PARAGRAPH, CARD))
        self.assertEqual(totals["missing"], 0)

    def test_the_highlight_covers_the_matching_words(self):
        found = find_phrase(PARAGRAPH, "Roasted Poblano Chowder")
        start, end = found.spans[0]
        self.assertEqual(found.status, "exact")
        self.assertEqual(PARAGRAPH[start:end], "roasted poblano chowder")

    def test_reworded_facts_are_recognised(self):
        self.assertEqual(find_phrase(PARAGRAPH, "herb garden with mismatched chairs").status, "reworded")

    def test_invented_facts_are_flagged(self):
        invented = {**CARD, "signatures": ["lobster thermidor"], "rating": 3.1, "price_range": 4}
        findings = check_card(PARAGRAPH, invented)
        self.assertEqual(findings["signatures"][0].status, "missing")
        self.assertEqual(findings["rating"].status, "missing")
        self.assertEqual(findings["price_range"].status, "missing")

    def test_accents_plurals_and_curly_apostrophes_do_not_matter(self):
        text = "Chez René’s crème brûlées are the talk of Napa."
        self.assertEqual(find_phrase(text, "creme brulee").status, "exact")
        self.assertEqual(find_phrase(text, "Chez René").status, "exact")

    def test_the_rating_is_not_confused_with_other_numbers(self):
        text = "Open since 1984 with 4 tables, a $4.50 coffee and a 4.5 star rating."
        start, end = find_rating(text, 4.5).spans[0]
        self.assertEqual(text[end : end + 5], " star")

    def test_dollar_amounts_are_not_mistaken_for_a_price_level(self):
        self.assertEqual(find_price("A $5 taco in a $$$ room", 1).status, "missing")
        self.assertEqual(find_price("A $5 taco in a $$$ room", 3).status, "exact")

    def test_empty_boxes_have_nothing_to_check(self):
        self.assertEqual(find_phrase(PARAGRAPH, "").status, "blank")
        for honest in ("not specified", "not described", "Not mentioned", "unknown", "N/A", "Unnamed restaurant"):
            self.assertEqual(find_phrase(PARAGRAPH, honest).status, "blank", honest)
        self.assertEqual(find_phrase(PARAGRAPH, "not a quiet place").status, "missing")
        self.assertEqual(find_rating(PARAGRAPH, None).status, "blank")


if __name__ == "__main__":
    unittest.main()
