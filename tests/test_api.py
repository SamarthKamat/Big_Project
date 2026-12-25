"""The website's back office: private copies, confirmations, limits and the practice terminal."""

import json
import os
import unittest
from unittest.mock import patch

from tests.samples import CARD, PARAGRAPH, THREE_RESTAURANTS, TemporaryDatabaseFile

FILES = TemporaryDatabaseFile()
FILES.path.rename(FILES.folder / "structured_restaurant_data.json")
(FILES.folder / "augmented_user_review.json").write_text(json.dumps([{"itemId": 1000003}]), "utf-8")
NO_AI = {k: "" for k in ("WATSONX_APIKEY", "WATSONX_PROJECT_ID", "LLM_BASE_URL", "LLM_MODEL")}

with patch.dict(os.environ, {"DATA_DIR": str(FILES.folder), **NO_AI}):
    from api import main

from fastapi.testclient import TestClient

ANNA = {"X-Visitor": "anna-0000-0000-0000"}
BEN = {"X-Visitor": "ben-11111-1111-1111"}


def tearDownModule():
    FILES.remove()


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.web = TestClient(main.app)
        main.recent_reads.clear()
        for visitor in (ANNA, BEN):
            self.web.post("/api/desk/reset", headers=visitor)

    def names(self, visitor):
        return [r["name"] for r in self.web.get("/api/desk", headers=visitor).json()["restaurants"]]

    def test_one_visitors_changes_are_invisible_to_others_and_to_the_original(self):
        reply = self.web.post("/api/desk/restaurants", headers=ANNA, json={"card": CARD, "confirmed": True})
        self.assertEqual(reply.status_code, 201)
        self.assertEqual(reply.json()["saved"]["itemId"], 1000004)
        self.assertIn("The Copper Ladle", self.names(ANNA))
        self.assertNotIn("The Copper Ladle", self.names(BEN))
        self.assertEqual(json.loads(main.RESTAURANTS.read_text("utf-8")), THREE_RESTAURANTS)

    def test_no_change_happens_without_confirmation(self):
        attempts = [
            self.web.post("/api/desk/restaurants", headers=ANNA, json={"card": CARD}),
            self.web.put("/api/desk/restaurants/1000001", headers=ANNA, json={"card": {"rating": 1}}),
            self.web.delete("/api/desk/restaurants/1000001", headers=ANNA),
            self.web.post("/api/desk/undo", headers=ANNA, json={}),
        ]
        self.assertEqual({r.status_code for r in attempts}, {409})
        self.assertEqual(self.web.get("/api/desk", headers=ANNA).json()["changes"], [])

    def test_edit_delete_and_undo(self):
        self.web.put("/api/desk/restaurants/1000001", headers=ANNA, json={"card": {"rating": 3.5}, "confirmed": True})
        desk = self.web.delete("/api/desk/restaurants/1000002?confirmed=true", headers=ANNA).json()
        self.assertEqual([(c["action"], c["itemId"]) for c in desk["changes"]], [("edit", 1000001), ("delete", 1000002)])
        for _ in range(2):
            desk = self.web.post("/api/desk/undo", headers=ANNA, json={"confirmed": True}).json()
        self.assertEqual(desk["restaurants"], THREE_RESTAURANTS)
        nothing_left = self.web.post("/api/desk/undo", headers=ANNA, json={"confirmed": True})
        self.assertEqual(nothing_left.status_code, 409)

    def test_a_bad_card_is_explained_in_plain_words(self):
        reply = self.web.post("/api/desk/restaurants", headers=ANNA, json={"card": {**CARD, "rating": 9}, "confirmed": True})
        self.assertEqual((reply.status_code, reply.json()["error"]), (422, '"Rating out of 5" must be a number from 0 to 5.'))
        missing = self.web.delete("/api/desk/restaurants/42?confirmed=true", headers=ANNA)
        self.assertEqual((missing.status_code, missing.json()["error"]), (404, "There is no restaurant with ID 42."))

    def test_visitor_codes_are_required_and_cannot_point_at_other_folders(self):
        self.assertEqual(self.web.get("/api/desk").status_code, 422)
        self.assertEqual(self.web.get("/api/desk", headers={"X-Visitor": "../../../../etc/passwd"}).status_code, 422)

    def test_old_desks_are_cleared_when_there_are_too_many(self):
        with patch.object(main.desks, "limit", 2):
            for number in range(4):
                visitor = {"X-Visitor": f"visitor-number-{number:04}"}
                self.web.delete("/api/desk/restaurants/1000001?confirmed=true", headers=visitor)
        self.assertLessEqual(len(list(main.desks.folder.iterdir())), 2)

    def test_reading_a_description_says_which_reader_was_used_and_saves_nothing(self):
        reply = self.web.post("/api/read", json={"description": PARAGRAPH}).json()
        self.assertEqual(reply["card"]["name"], "The Copper Ladle")
        self.assertFalse(reply["uses_ai"])
        self.assertIn("no AI", reply["reader"])
        self.assertEqual(self.names(ANNA), [r["name"] for r in THREE_RESTAURANTS])

    def test_too_many_readings_in_a_minute_are_refused(self):
        codes = [self.web.post("/api/read", json={"description": PARAGRAPH}).status_code
                 for _ in range(main.READS_PER_MINUTE + 1)]
        self.assertEqual(codes[-1], 429)
        self.assertEqual(set(codes[:-1]), {200})

    def test_the_ai_is_not_used_beyond_its_daily_limit_or_twice_for_the_same_text(self):
        class CountingAI:
            label, calls = "Pretend AI", 0
            def complete(self, system_msg, prompt_txt):
                self.calls += 1
                return json.dumps(CARD)
        ai = CountingAI()
        reader = main.Reader(ai, daily_limit=1)
        self.assertEqual(reader(PARAGRAPH).reader, "Pretend AI")
        reader(PARAGRAPH)
        self.assertEqual(ai.calls, 1)
        over_limit = reader(PARAGRAPH + " Cash only.")
        self.assertEqual(ai.calls, 1)
        self.assertIn("allowance", over_limit.note)

    def test_the_terminal_runs_the_real_app_one_answer_at_a_time(self):
        def typed(*lines):
            return self.web.post("/api/terminal", json={"typed": list(lines)}).json()
        start = typed()
        self.assertIn("3 restaurants on file", start["screen"])
        self.assertEqual(start["question"], "Choose 1 to 8: ")
        self.assertIn("SECURITY CHECK", typed("6", "1000001")["screen"])
        self.assertIn("2 restaurants on file", typed("6", "1000001", "yes")["screen"])
        self.assertTrue(typed("8")["finished"])
        self.assertIn("3 restaurants on file", typed()["screen"])  # every session starts fresh

    def test_health(self):
        self.assertEqual(self.web.get("/api/health").json()["ok"], True)


if __name__ == "__main__":
    unittest.main()
