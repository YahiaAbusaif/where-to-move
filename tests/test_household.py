"""How many people move, and what that does to the living cost."""
import unittest

from tests import helpers
from tests.scoring_helpers import answers, context, country
from wtm import data
from wtm.constants import CATEGORY_KEYS
from wtm.knockouts import must_fail
from wtm.persona import build_answers
from wtm.rank import _ranking_md, rank
from wtm.scoring import household_multiplier, household_size, score_category
from wtm.validate import validate_answers

NICE = {k: "nice" for k in CATEGORY_KEYS}


class HouseholdTest(unittest.TestCase):
    def test_without_numbers_the_family_answer_decides(self):
        for family, size, cost in (("single", (1, 0), 1.0), ("married", (2, 0), 1.5), ("other", (1, 0), 1.0),
                                   ("married_children", (2, 2), 2.1), ("single_children", (1, 2), 1.6)):
            self.assertEqual(household_size(answers(family=family)), size, family)
            self.assertAlmostEqual(household_multiplier(answers(family=family)), cost, msg=family)

    def test_exact_numbers_count(self):
        for kw, cost in ((dict(family="married_children", children=1), 1.8),
                         (dict(family="married_children", children=4), 2.7),
                         (dict(family="married_children", adults=3, children=1), 2.3),
                         (dict(family="married_children", adults=3), 2.0),
                         (dict(family="single", adults=2), 1.5), (dict(family="other", adults=4, children=1), 2.8)):
            self.assertAlmostEqual(household_multiplier(answers(**kw)), cost, msg=str(kw))

    def test_numbers_that_contradict_the_family_are_refused(self):
        for kw in (dict(family="single", children=1), dict(family="married", adults=1),
                   dict(family="married", children=2), dict(family="married_children", children=0),
                   dict(family="married_children", adults=2, children=0), dict(family="single", children=-1),
                   dict(family="single", adults=0), dict(family="single", adults=1.5), dict(family="other", adults=True),
                   dict(family="other", children="3"), dict(family="other", adults=31)):
            self.assertEqual(len(validate_answers(answers(importance=NICE, **kw))), 1, kw)
        for kw in (dict(family="single", adults=2), dict(family="married_children", adults=3, children=0),
                   dict(family="single_children", children=3), dict(family="single", adults=None, children=None)):
            self.assertEqual(validate_answers(answers(importance=NICE, **kw)), [], kw)

    def test_a_profile_says_that_it_assumed_two_children(self):
        personas = data.load_json(helpers.SKILL_DIR / "data" / "personas.json")
        given = {"nationalities": ["CO"], "current_country": "CO", "languages": ["es"], "monthly_income_usd": 1800,
                 "savings_usd": 5000, "family": "married_children", "why_move": [], "income_source": "job_seeker"}
        got, lines, _none = build_answers("family", given, personas)
        self.assertEqual((got["children"], got["assumed"]["children"]), (2, 2))
        self.assertIn("children: 2", " ".join(lines))
        self.assertEqual(build_answers("family", dict(got, family="married"), personas)[0].get("children"), None)
        for own in ({"children": 3}, {"adults": 3}):
            self.assertNotIn("children", build_answers("family", dict(given, **own), personas)[0]["assumed"])

    def test_a_cost_equal_to_the_budget_is_within_it(self):
        ctx = context()
        a = answers(family="married_children", children=4, budget_usd=3672)
        self.assertIsNone(must_fail("cost", "XX", country(cost_single_usd=1360), a, ctx))
        self.assertEqual(score_category("cost", "XX", country(cost_single_usd=1360), a, ctx), 5)

    def test_the_ranking_says_who_it_counted(self):
        ctx = context()
        a = answers(nationalities=["BB"], family="married_children", children=3)
        text = _ranking_md(rank(a, {"cost": 100}, ctx), ctx)
        self.assertIn("Household: 2 aged 14 or more and 3 younger, living cost counted as 2.4 times one person", text)


if __name__ == "__main__":
    unittest.main()
