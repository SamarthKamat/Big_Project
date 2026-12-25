"""The Reader, Inspector and Fixer loop, tested with a pretend AI that gives scripted answers."""

import json
import unittest

from connoisseur.structuring import StructuringError, structure_restaurant
from tests.samples import CARD, PARAGRAPH

GOOD = json.dumps(CARD)


class ScriptedAI:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.requests = []

    def __call__(self, system_msg, prompt_txt):
        self.requests.append((system_msg, prompt_txt))
        return self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]


class StructuringTests(unittest.TestCase):
    def test_a_good_first_answer_is_accepted_without_repairs(self):
        ai = ScriptedAI(GOOD)
        result = structure_restaurant(PARAGRAPH, ai)
        self.assertEqual(result.card.name, "The Copper Ladle")
        self.assertEqual(result.repairs, 0)
        self.assertEqual(len(ai.requests), 1)

    def test_the_fixer_gets_the_broken_card_and_the_error_report(self):
        broken = GOOD.replace('"rating": 4.6', '"rating": "four and a half"')
        ai = ScriptedAI(broken, GOOD)
        result = structure_restaurant(PARAGRAPH, ai)
        self.assertEqual(result.repairs, 1)
        self.assertEqual([step.role for step in result.steps], ["reader", "fixer"])
        self.assertEqual(result.steps[0].problems, ['"Rating out of 5" must be a number from 0 to 5.'])
        repair_request = ai.requests[1][1]
        self.assertIn("four and a half", repair_request)
        self.assertIn("rating", repair_request)

    def test_a_miscounted_price_and_wrong_rating_are_corrected_from_the_text(self):
        text = PARAGRAPH + " Rated 4.6/5. Price range: $$$$"
        text = text.replace("a modest $$ price tag", "a modest price tag")
        wrong = json.dumps({**CARD, "price_range": 3, "rating": 4.9})
        result = structure_restaurant(text, ScriptedAI(wrong))
        self.assertEqual((result.card.price_range, result.card.rating), (4, 4.6))
        self.assertEqual(result.steps[-1].role, "fact-checker")
        self.assertIn("the AI wrote 3, the description says 4", result.steps[-1].problems[1])

    def test_numbers_are_left_alone_when_the_text_is_ambiguous(self):
        text = PARAGRAPH + " Lunch is $, dinner is $$$."
        result = structure_restaurant(text, ScriptedAI(GOOD))
        self.assertEqual(result.card.price_range, 2)
        self.assertEqual([step.role for step in result.steps], ["reader"])

    def test_the_fixer_can_see_the_original_description(self):
        incomplete = json.dumps({k: v for k, v in CARD.items() if k != "environment"})
        ai = ScriptedAI(incomplete, GOOD)
        structure_restaurant(PARAGRAPH, ai)
        self.assertIn("mismatched chairs and a tiny herb garden", ai.requests[1][1])

    def test_words_that_are_not_in_the_text_go_back_to_the_ai_once(self):
        copied = json.dumps({**CARD, "type": "upscale steakhouse"})
        ai = ScriptedAI(copied, '{"type": "cozy soup bar", "name": "Something Else"}')
        result = structure_restaurant(PARAGRAPH, ai)
        self.assertEqual(result.card.model_dump(), CARD)  # only the doubtful box was touched
        self.assertEqual([step.role for step in result.steps], ["reader", "fact-checker", "fixer"])
        self.assertIn('"upscale steakhouse" are not in the description', result.steps[1].problems[0])
        self.assertNotIn("steakhouse", ai.requests[1][1].split("Read the description again")[1])

    def test_a_second_answer_that_is_not_in_the_text_either_is_refused(self):
        copied = json.dumps({**CARD, "type": "upscale steakhouse"})
        for answer in ('{"type": "rooftop lounge"}', '{"type": null}', "[]", "I am not sure."):
            ai = ScriptedAI(copied, answer)
            result = structure_restaurant(PARAGRAPH, ai)
            self.assertEqual(result.card.type, "upscale steakhouse")
            self.assertEqual([step.role for step in result.steps], ["reader", "fact-checker"])
            self.assertEqual(len(ai.requests), 2)

    def test_an_invented_dish_is_removed(self):
        invented = json.dumps({**CARD, "signatures": ["roasted poblano chowder", "lobster thermidor"]})
        result = structure_restaurant(PARAGRAPH, ScriptedAI(invented, '{"signatures": ["roasted poblano chowder"]}'))
        self.assertEqual(result.card.signatures, ["roasted poblano chowder"])

    def test_words_around_the_card_are_trimmed_without_asking_the_ai_again(self):
        ai = ScriptedAI(f"Sure! Here is the card:\n```json\n{GOOD}\n```")
        result = structure_restaurant(PARAGRAPH, ai)
        self.assertEqual([step.role for step in result.steps], ["reader", "trimmer"])
        self.assertEqual(len(ai.requests), 1)

    def test_an_ai_that_never_gets_it_right_is_stopped(self):
        ai = ScriptedAI("I would rather talk about the weather.")
        with self.assertRaises(StructuringError):
            structure_restaurant(PARAGRAPH, ai, max_repairs=3)
        self.assertEqual(len(ai.requests), 4)  # one reading and three repairs

    def test_too_short_and_too_long_descriptions_are_refused_before_calling_the_ai(self):
        ai = ScriptedAI(GOOD)
        for text in ("", "Nice tacos.", "word " * 2000):
            with self.assertRaises(StructuringError):
                structure_restaurant(text, ai)
        self.assertEqual(ai.requests, [])


if __name__ == "__main__":
    unittest.main()
