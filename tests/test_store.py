"""The filing cabinet: saving, backing up, undoing, and never losing data."""

import json
import unittest
from unittest.mock import patch

from pydantic import ValidationError

from connoisseur.store import DatabaseError, RestaurantDatabase
from tests.samples import CARD, THREE_RESTAURANTS, TemporaryDatabaseFile


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.file = TemporaryDatabaseFile()
        self.addCleanup(self.file.remove)
        self.db = RestaurantDatabase(self.file.path)

    def test_add_gives_the_next_id_and_saves(self):
        saved = self.db.add(CARD)
        self.assertEqual(saved["itemId"], 1000004)
        self.assertEqual(self.file.read()[-1], saved)

    def test_a_deleted_id_is_never_used_again(self):
        self.db.delete(1000003)
        self.assertEqual(self.db.add(CARD)["itemId"], 1000004)

    def test_ids_used_by_reviews_are_kept_free(self):
        db = RestaurantDatabase(self.file.path, reserved_ids=[1000010])
        self.assertEqual(db.add(CARD)["itemId"], 1000011)

    def test_an_invalid_card_is_refused_and_the_file_is_untouched(self):
        with self.assertRaises(ValidationError):
            self.db.add({**CARD, "rating": 11})
        with self.assertRaises(ValidationError):
            self.db.update(1000001, {"name": ""})
        self.assertEqual(self.file.read(), THREE_RESTAURANTS)

    def test_the_id_cannot_be_changed_by_an_edit(self):
        after = self.db.update(1000001, {"itemId": 5, "vibe": "calm"})
        self.assertEqual((after["itemId"], after["vibe"]), (1000001, "calm"))

    def test_the_previous_version_is_kept_as_a_backup(self):
        self.db.delete(1000002)
        backup = json.loads(self.db.backup_path.read_text(encoding="utf-8"))
        self.assertEqual(backup, THREE_RESTAURANTS)

    def test_undo_walks_back_through_every_kind_of_change(self):
        self.db.add(CARD)
        self.db.update(1000001, {"rating": 3})
        self.db.delete(1000002)
        for _ in range(3):
            self.assertIsNotNone(self.db.undo())
        self.assertEqual(self.file.read(), THREE_RESTAURANTS)
        self.assertIsNone(self.db.undo())

    def test_a_crash_while_saving_leaves_the_old_file_intact(self):
        with patch("connoisseur.store.os.replace", side_effect=OSError("power cut")):
            with self.assertRaises(OSError):
                self.db.delete(1000001)
        self.assertEqual(self.file.read(), THREE_RESTAURANTS)
        self.assertEqual(len(self.db), 3)
        self.assertEqual(list(self.file.folder.glob("*.tmp")), [])

    def test_a_damaged_file_gives_a_helpful_message(self):
        self.file.path.write_text('[{"name": "Half a rec', encoding="utf-8")
        with self.assertRaisesRegex(DatabaseError, "damaged"):
            RestaurantDatabase(self.file.path)

    def test_search_needs_every_word(self):
        self.assertEqual([r["itemId"] for r in self.db.search("CORTEZ santa")], [1000002])
        self.assertEqual(self.db.search("   "), [])
        self.assertEqual(self.db.search("signatures"), [])  # the names of the boxes do not count


if __name__ == "__main__":
    unittest.main()
