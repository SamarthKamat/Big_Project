"""Lab 3 unit tests: a pretend person types answers and we check what ends up in the file."""

import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from connoisseur.cli import RestaurantManager
from connoisseur.entry import NewEntry
from connoisseur.evidence import check_card
from connoisseur.schema import Restaurant
from connoisseur.store import RestaurantDatabase
from connoisseur.structuring import StructuringError
from tests.samples import CARD, PARAGRAPH, THREE_RESTAURANTS, TemporaryDatabaseFile


def pretend_structuring(description):
    """Stands in for the AI so the tests are instant and always give the same answer."""
    return NewEntry(Restaurant(**CARD), check_card(description, CARD), [], "Pretend AI")


class CommandLineTests(unittest.TestCase):
    def setUp(self):
        self.file = TemporaryDatabaseFile()
        self.addCleanup(self.file.remove)

    def use_app(self, *typed, structure=pretend_structuring):
        """Run the real app while typing the given answers, then return what it printed."""
        app = RestaurantManager(RestaurantDatabase(self.file.path), structure)
        screen = io.StringIO()
        with patch("builtins.input", side_effect=[*typed, "8"]), redirect_stdout(screen):
            app.run()
        return screen.getvalue()

    # adding
    def test_add_saves_the_new_restaurant_after_yes(self):
        screen = self.use_app("4", PARAGRAPH, "", "yes")
        saved = self.file.read()
        self.assertEqual(len(saved), 4)
        self.assertEqual(saved[-1], {**CARD, "itemId": 1000004})
        self.assertIn("SECURITY CHECK", screen)

    def test_add_is_cancelled_by_anything_but_yes(self):
        for answer in ("no", "", "y", "yes please"):
            self.use_app("4", PARAGRAPH, "", answer)
            self.assertEqual(self.file.read(), THREE_RESTAURANTS)

    def test_add_accepts_a_description_pasted_over_several_lines(self):
        heard = []
        def listen(description):
            heard.append(description)
            return pretend_structuring(description)
        self.use_app("4", "First line.", "Second line.", "", "no", structure=listen)
        self.assertEqual(heard, ["First line. Second line."])

    def test_nothing_is_saved_when_the_ai_cannot_read_the_description(self):
        def confused(description):
            raise StructuringError("The AI could not produce a valid card.")
        screen = self.use_app("4", PARAGRAPH, "", structure=confused)
        self.assertIn("could not produce", screen)
        self.assertEqual(self.file.read(), THREE_RESTAURANTS)

    # deleting
    def test_delete_removes_the_restaurant_after_yes(self):
        self.use_app("6", "1000002", "yes")
        self.assertEqual([r["itemId"] for r in self.file.read()], [1000001, 1000003])

    def test_delete_is_cancelled_by_no(self):
        screen = self.use_app("6", "1000002", "no")
        self.assertIn("Cancelled", screen)
        self.assertEqual(self.file.read(), THREE_RESTAURANTS)

    def test_deleting_an_unknown_id_changes_nothing(self):
        self.assertIn("no restaurant with ID 999", self.use_app("6", "999"))
        self.assertEqual(self.file.read(), THREE_RESTAURANTS)

    # editing
    def test_edit_changes_one_box_after_yes(self):
        self.use_app("5", "cortez", "5", "4.8", "yes")
        self.assertEqual(self.file.read()[1], {**THREE_RESTAURANTS[1], "rating": 4.8})

    def test_edit_understands_lists_dollar_signs_and_none(self):
        self.use_app("5", "1000001", "7", "duck; souffle ;", "yes",
                     "5", "1000001", "6", "$$$", "yes",
                     "5", "1000001", "8", "none", "yes")
        edited = self.file.read()[0]
        self.assertEqual(edited["signatures"], ["duck", "souffle"])
        self.assertEqual(edited["price_range"], 3)
        self.assertIsNone(edited["vibe"])

    def test_edit_refuses_an_impossible_rating(self):
        screen = self.use_app("5", "1000001", "5", "11")
        self.assertIn("must be a number from 0 to 5", screen)
        self.assertEqual(self.file.read(), THREE_RESTAURANTS)

    def test_edit_is_cancelled_by_no(self):
        self.use_app("5", "1000001", "1", "New Name", "no")
        self.assertEqual(self.file.read(), THREE_RESTAURANTS)

    # undo, browsing and mistakes
    def test_undo_brings_a_deleted_restaurant_back(self):
        self.use_app("6", "1000002", "yes", "7", "yes")
        self.assertEqual(self.file.read(), THREE_RESTAURANTS)

    def test_browsing_never_changes_the_file(self):
        screen = self.use_app("1", "2", "Noodle", "3", "santa monica", "3", "zzz", "7")
        for text in ("Maison Verdier", "Noodle Harbor", "not mentioned", "1 found", "Nothing matches", "nothing to undo"):
            self.assertIn(text, screen)
        self.assertEqual(self.file.read(), THREE_RESTAURANTS)

    def test_a_wrong_menu_choice_just_asks_again(self):
        self.assertIn("Please type a number from 1 to 8", self.use_app("banana", "0"))


if __name__ == "__main__":
    unittest.main()
