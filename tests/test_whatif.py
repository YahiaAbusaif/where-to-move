"""What moves when one answer changes. Nothing is saved."""
import copy
import unittest

from tests import helpers
from tests.scoring_helpers import answers, context
from tests.study_helpers import give_study_route, student, study_context
from wtm import data
from wtm.constants import CATEGORY_KEYS
from wtm.weights import propose_weights
from wtm.whatif import changed_answers, parse_changes, what_if_md

PERSONAS = data.load_json(helpers.SKILL_DIR / "data" / "personas.json")


class ParseTest(unittest.TestCase):
    def test_values(self):
        got = parse_changes(["budget_usd=1500", "importance.cost=must", 'why_move=["cost"]', "invest=null", "stay=over_5y"])
        self.assertEqual(got, [("budget_usd", 1500), ("importance.cost", "must"), ("why_move", ["cost"]),
                               ("invest", None), ("stay", "over_5y")])

    def test_the_lifestyle_can_be_changed(self):
        got = parse_changes(["lifestyle.housing=own_room", "lifestyle.flex=some", 'lifestyle.flex_on=["food"]'])
        self.assertEqual(got[0], ("lifestyle.housing", "own_room"))

    def test_mistakes_are_named(self):
        for bad in ("lifestyle.rooms=2", "lifestyle=cook", "budget_usd", "=5", "budgt=5", "importance.cots=must", "budget_usd.x=1", "preferences.climat=1",
                    "persona=family", "assumed=1"):
            with self.assertRaises(ValueError, msg=bad):
                parse_changes([bad])


class ChangeTest(unittest.TestCase):
    def test_the_old_answers_stay(self):
        a = answers(budget_usd=2000)
        before = copy.deepcopy(a)
        new, _notes = changed_answers(a, [("budget_usd", 900), ("importance.cost", "must")], PERSONAS)
        self.assertEqual(a, before)
        self.assertEqual((new["budget_usd"], new["importance"]["cost"]), (900, "must"))

    def test_an_exact_income_replaces_the_band(self):
        new, _n = changed_answers(answers(income_band_max=5000), [("monthly_income_usd", 4000)], PERSONAS)
        self.assertIsNone(new["income_band_max"])

    def test_a_profile_budget_follows_the_income(self):
        a = data.load_json(helpers.FIXTURES / "personas" / "remote_quick.json")
        new, notes = changed_answers(a, [("monthly_income_usd", 6000)], PERSONAS)
        self.assertEqual(new["budget_usd"], 6000)
        self.assertTrue(any("budget_usd" in n for n in notes), notes)

    def test_a_failed_route_check_counts_again_when_the_route_answers_change(self):
        a = answers(route_failed=["BB"])
        self.assertEqual(changed_answers(a, [("savings_usd", 90000)], PERSONAS)[0]["route_failed"], [])
        self.assertEqual(changed_answers(a, [("budget_usd", 900)], PERSONAS)[0]["route_failed"], ["BB"])

    def test_too_late_counts_again_when_the_date_or_a_route_answer_changes(self):
        a = answers(too_late=["BB"], move_by="2027-03", date_fixed=True, savings_usd=10000)
        for change in (("move_by", "2027-09"), ("date_fixed", False), ("savings_usd", 90000),
                       ("current_country", "DD")):
            new, notes = changed_answers(a, [change], PERSONAS)
            self.assertEqual(new["too_late"], [], change)
            self.assertIn("1 that came too late for your date counts again, it needs a new check", notes)
        for change in (("budget_usd", 900), ("date_reason", "school"), ("move_by", "2027-03")):
            self.assertEqual(changed_answers(a, [change], PERSONAS)[0]["too_late"], ["BB"], change)


class StudyChangeTest(unittest.TestCase):
    def test_a_study_answer_is_a_known_path(self):
        self.assertEqual(parse_changes(["study.funding=full", "study.start=2027-09", "importance.study=must"]),
                         [("study.funding", "full"), ("study.start", "2027-09"), ("importance.study", "must")])
        for bad in ("study.nonsense=1", "study=1"):
            with self.assertRaises(ValueError, msg=bad):
                parse_changes([bad])

    def test_full_funding_takes_the_budget_out(self):
        new, notes = changed_answers(student(), [("study.funding", "full")], PERSONAS)
        self.assertNotIn("budget_usd", new)
        self.assertEqual(new["importance"]["cost"], "none")
        self.assertEqual(notes, ["budget_usd and the cost are not counted: a full scholarship pays for living there"])

    def test_full_funding_moves_a_budget_lead_to_the_scholarship(self):
        note = "study.lead: budget to scholarship, because a full scholarship leaves no budget to start from"
        new, notes = changed_answers(student(lead="budget", then="scholarship"), [("study.funding", "full")], PERSONAS)
        self.assertEqual((new["study"]["lead"], "then" in new["study"]), ("scholarship", False))
        self.assertIn(note, notes)
        new, _notes = changed_answers(student(lead="budget", then="university"),
                                      [("study.funding", "full"), ("study.lead", "value")], PERSONAS)
        self.assertEqual((new["study"]["lead"], new["study"]["then"]), ("value", "university"))

    def test_another_home_asks_for_a_new_study_check(self):
        new, _notes = changed_answers(student(route_failed=["BB"]), [("current_country", "AA")], PERSONAS)
        self.assertEqual(new["route_failed"], [])

    def test_a_study_answer_asks_for_a_new_check(self):
        a = student(route_failed=["BB"], too_late=["AA"], start="2027-09", date_fixed=True)
        for change in (("study.after", "return"), ("languages", ["pt"]), ("budget_usd", 700)):
            new, _notes = changed_answers(a, [change], PERSONAS)
            self.assertEqual((new["route_failed"], new["too_late"]), ([], []), change)
        new, _notes = changed_answers(a, [("religion", "none")], PERSONAS)
        self.assertEqual((new["route_failed"], new["too_late"]), (["BB"], ["AA"]))

    def test_the_permit_of_both_sides_is_a_students(self):
        ctx = give_study_route(study_context(), "AA", 1000)
        text = what_if_md(student(), propose_weights(student())[0], parse_changes(["savings_usd=9000"]), ctx, PERSONAS)
        self.assertIn("no longer route-funds:study:9000", text)


class WhatIfTest(unittest.TestCase):
    def run_it(self, sets, weights=None, **kw):
        a = answers(**dict({"nationalities": ["AA"], "current_country": "DD", "monthly_income_usd": 2600,
                            "importance": dict({k: "none" for k in CATEGORY_KEYS}, cost="very", safety="very")}, **kw))
        return what_if_md(a, weights or propose_weights(a)[0], parse_changes(sets), context(), PERSONAS)

    def test_a_live_cost_does_not_follow_a_new_lifestyle(self):
        ctx = context()
        ctx.live_costs = {"BB": {"usd_month": 2100, "for": {
            "housing": "own_flat", "area": "ordinary", "food": "mixed", "transport": "public", "adults": 1, "children": 0}}}
        a = answers(nationalities=["AA", "BB"], current_country="DD", budget_usd=2000, lifestyle={"housing": "own_flat"},
                    importance=dict({k: "none" for k in CATEGORY_KEYS}, cost="must"))
        text = what_if_md(a, {"cost": 100}, parse_changes(["lifestyle.housing=own_room"]), ctx, PERSONAS)
        self.assertIn("Comes in: 1", text)
        self.assertIn("live cost of BB was read for your old answers", text)

    def test_time_moves_nothing_in_the_ranking(self):
        for change in ("move_by=2027-03", "date_reason=visa", "move_by=null"):
            self.assertIn("The ranking stays the same", self.run_it([change]))
        self.assertIn("The ranking stays the same", self.run_it(["date_fixed=true"], move_by="2027-03"))

    def test_a_country_that_comes_in(self):
        text = self.run_it(["monthly_income_usd=3500"])
        self.assertIn("monthly_income_usd: 2,600 to 3,500", text)
        self.assertRegex(text, r"(?s)Comes in.*Betaland")
        self.assertRegex(text, r"Countries in the ranking \| \d+ \| \d+")

    def test_a_country_that_goes_out_says_why(self):
        text = self.run_it(["importance.cost=must", "budget_usd=1300"], monthly_income_usd=3500)
        self.assertRegex(text, r"(?s)Goes out.*Betaland.*above the 1,300 budget")

    def test_nothing_moves(self):
        self.assertIn("The ranking stays the same", self.run_it(["savings_usd=10001"]))

    def test_own_points_are_kept_when_the_change_does_not_touch_them(self):
        own = {"cost": 90, "safety": 10}
        self.assertNotIn("points", self.run_it(["savings_usd=10001"], weights=own))
        self.assertIn("points you changed yourself are not in it", self.run_it(["importance.cost=nice"], weights=own))

    def test_a_change_that_is_not_valid(self):
        for bad in ("stay=forever", "importance.cost=[]", "religion=[]", "why_move=[{}]", "family=[]", "languages=5",
                    "preferences.taxes={}", "nationalities=[[]]", "preferences.language=5"):
            with self.assertRaises(ValueError, msg=bad):
                self.run_it([bad])
            quick = data.load_json(helpers.FIXTURES / "personas" / "remote_quick.json")
            with self.assertRaises(ValueError, msg=bad):
                what_if_md(quick, propose_weights(quick)[0], parse_changes([bad]), context(), PERSONAS)

    def test_the_same_value_clears_no_route_check(self):
        a = answers(route_failed=["BB"], savings_usd=10000)
        self.assertEqual(changed_answers(a, [("savings_usd", 10000)], PERSONAS)[0]["route_failed"], ["BB"])

    def test_a_budget_that_changes_no_place_is_still_told(self):
        a = dict(monthly_income_usd=3500, importance=dict({k: "none" for k in CATEGORY_KEYS}, safety="very"),
                 budget_usd=1300)
        text = self.run_it(["budget_usd=1600"], **a)
        self.assertRegex(text, r"living cost within the budget \| 1 \| 2")

    def test_deep_dive_scores_are_named_as_old(self):
        a = answers(nationalities=["BB"], current_country="DD", importance=dict({k: "none" for k in CATEGORY_KEYS}, religion="very"))
        text = what_if_md(a, {"religion": 100}, parse_changes(["religion=muslim"]), context(), PERSONAS,
                          verified={"AA": {"religion": 10}})
        self.assertIn("Scores from your deep dives are used as they were", text)

    def test_the_language_wish_and_extra_categories_can_change(self):
        new = changed_answers(answers(language={"mode": "close"}),
                              parse_changes(["preferences.language.mode=speak", "custom_categories=[]"]), PERSONAS)[0]
        self.assertEqual(new["preferences"]["language"], {"mode": "speak"})


if __name__ == "__main__":
    unittest.main()
