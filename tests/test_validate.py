import unittest

from tests.scoring_helpers import answers
from wtm.constants import CATEGORY_KEYS
from wtm.validate import validate_answers, validate_live_costs, validate_weights


def full(**kw):
    return answers(importance={k: "nice" for k in CATEGORY_KEYS}, **kw)


def weights(**kw):
    w = {k: 0 for k in CATEGORY_KEYS}
    w.update(kw)
    return w


ALL_NICE = {k: "nice" for k in CATEGORY_KEYS}


class ValidateAnswersTest(unittest.TestCase):
    def test_complete_answers_are_valid(self):
        a = full(cultures=["western"], services=["healthcare"], ownership=["property"], language={"mode": "close"},
                 kept_countries=["BB"])
        self.assertEqual(validate_answers(a), [])

    def test_family_citizenship(self):
        self.assertEqual(validate_answers(full(family_citizenship=["birth", "children", "wife", "husband"])), [])
        problems = validate_answers(full(family_citizenship=["birth", "parents"]))
        self.assertTrue(any("preferences.family_citizenship" in p and "'parents'" in p for p in problems))
        self.assertTrue(validate_answers(full(family_citizenship="birth")))

    def test_invest_is_yes_no_or_left_out(self):
        for value in ("yes", "no", None):
            self.assertEqual(validate_answers(answers(invest=value, importance=ALL_NICE)), [], value)
        self.assertEqual(validate_answers(answers(invest="maybe", importance=ALL_NICE)),
                         ["invest: 'maybe' is not one of yes, no"])

    def test_a_single_parent_is_a_family(self):
        self.assertEqual(validate_answers(answers(family="single_children", importance=ALL_NICE)), [])

    def test_a_budget_may_be_left_out_only_when_cost_is_not_counted(self):
        a = answers(importance=dict(ALL_NICE, cost="none"))
        del a["budget_usd"]
        self.assertEqual(validate_answers(a), [])
        a["importance"]["cost"] = "very"
        self.assertEqual(validate_answers(a), ["budget_usd: must be a number of USD, 0 or more"])

    def test_justice_and_health_costs(self):
        a = full(justice=["corruption", "same_law", "speech"], health_costs=True)
        self.assertEqual(validate_answers(a), [])
        problems = validate_answers(full(justice=["courts"], health_costs="yes"))
        self.assertTrue(any("preferences.justice" in p for p in problems))
        self.assertTrue(any("preferences.health_costs" in p for p in problems))
        self.assertTrue(validate_answers(full(justice="speech")))

    def test_reference_country_safety_limit_and_rent(self):
        known = {"AA", "BB"}
        base = {"nationalities": ["AA"]}
        for good in (dict(reference_country="BB", safety_limit="safer", rent_now_usd=0),
                     dict(reference_country=None, safety_limit="less_ok", rent_now_usd=None),
                     dict(safety_limit="same", rent_now_usd=550.5), dict(safety_limit="fixed")):
            self.assertEqual(validate_answers(full(**base, **good), known), [], good)
        for name, value in (("reference_country", "ZZ"), ("reference_country", "bb"), ("reference_country", ""),
                            ("safety_limit", "safe"), ("rent_now_usd", -1), ("rent_now_usd", "300")):
            problems = validate_answers(full(**base, **{name: value}), known)
            self.assertEqual(len(problems), 1, (name, value))
            self.assertIn(name, problems[0])

    def test_visit_days(self):
        for good in (14, 30, 60, 90, None):
            self.assertEqual(validate_answers(full(stay="short_visits", visit_days=good)), [], good)
        self.assertEqual(validate_answers(full(stay="over_5y", visit_days=60)), [])
        for bad in (45, "60", True, [60]):
            problems = validate_answers(full(stay="short_visits", visit_days=bad))
            self.assertEqual(len(problems), 1, bad)
            self.assertIn("visit_days", problems[0])

    def test_lowercase_country_codes_are_problems(self):
        problems = validate_answers(full(nationalities=["br"], current_country="br"))
        self.assertTrue(any("nationalities" in p for p in problems))
        self.assertTrue(any("current_country" in p for p in problems))

    def test_unknown_country_codes_are_problems(self):
        known = {"AA", "BB", "GB"}
        self.assertEqual(validate_answers(full(nationalities=["AA"], kept_countries=["BB"]), known), [])
        for name in ("nationalities", "spouse_nationalities", "blacklist", "auto_exclusions_kept", "kept_countries"):
            problems = validate_answers(full(**dict({"nationalities": ["AA"]}, **{name: ["AA", "ZZ"]})), known)
            self.assertEqual(len(problems), 1, name)
            self.assertIn(f"{name}: 'ZZ'", problems[0])
        problems = validate_answers(full(nationalities=["AA"], current_country="UK"), known)
        self.assertEqual(len(problems), 1)
        self.assertIn("current_country: 'UK'", problems[0])
        self.assertIn("GB", problems[0])

    def test_codes_are_not_looked_up_without_the_countries(self):
        self.assertEqual(validate_answers(full(nationalities=["ZZ"])), [])

    def test_unknown_income_source_is_a_problem(self):
        self.assertTrue(any("income_source" in p for p in validate_answers(full(income_source="freelance"))))

    def test_unknown_service_and_ownership_are_problems(self):
        problems = validate_answers(full(services=["internet"], ownership=["land"]))
        self.assertTrue(any("services" in p for p in problems))
        self.assertTrue(any("ownership" in p for p in problems))

    def test_bad_and_missing_importance_are_problems(self):
        imp = {k: "nice" for k in CATEGORY_KEYS}
        imp["safety"] = "high"
        del imp["jobs"]
        problems = validate_answers(answers(importance=imp))
        self.assertTrue(any("safety" in p for p in problems))
        self.assertTrue(any("jobs" in p for p in problems))

    def test_target_language_needs_a_target(self):
        self.assertTrue(validate_answers(full(language={"mode": "target"})))


class LifestyleTest(unittest.TestCase):
    def problems(self, lifestyle, **kw):
        return validate_answers(full(lifestyle=lifestyle, **kw))

    def test_good_ones(self):
        for good in ({}, {"housing": "shared_room"}, {"food": "cook", "flex": "keep"},
                     {"housing": "own_flat", "area": "modern", "food": "eat_out", "transport": "car", "flex": "some",
                      "flex_on": ["area", "transport"]}, {"flex": "some"}, None):
            self.assertEqual(self.problems(good), [], good)
        self.assertEqual(self.problems({"housing": "own_room"}, family="married"), [])

    def test_one_line_for_each_mistake(self):
        for bad in ({"housing": "villa"}, {"area": "posh"}, {"rooms": 2}, {"flex": "maybe"}, ["cook"],
                    {"flex": "some", "flex_on": ["rent"]}, {"flex": "some", "flex_on": "area"},
                    {"flex": "keep", "flex_on": ["area"]}, {"flex_on": ["area"]}):
            self.assertEqual(len(self.problems(bad)), 1, bad)

    def test_a_room_must_hold_the_household(self):
        for housing, kw in (("shared_room", dict(family="married")), ("shared_room", dict(family="single", adults=2)),
                            ("own_room", dict(family="single_children", children=1)),
                            ("own_room", dict(family="single", adults=3))):
            found = self.problems({"housing": housing}, **kw)
            self.assertEqual(len(found), 1, (housing, kw))
            self.assertIn("lifestyle.housing", found[0])


class OddNumberTest(unittest.TestCase):
    def test_a_number_without_end_is_refused(self):
        for key in ("budget_usd", "savings_usd", "monthly_income_usd"):
            self.assertTrue(validate_answers(full(**{key: float("inf")})), key)
        made_for = {"housing": "own_flat", "area": "ordinary", "food": "mixed", "transport": "public", "adults": 1,
                    "children": 0}
        self.assertEqual(validate_live_costs({"BB": {"usd_month": 900, "for": made_for}}, {"BB": {}}), [])
        self.assertEqual(len(validate_live_costs({"BB": {"usd_month": float("inf"), "for": made_for}}, {"BB": {}})), 1)
        for people in ({"adults": True}, {"children": False}, {"adults": 0}, {"adults": 1.5}, {"children": -1}):
            self.assertEqual(len(validate_live_costs(
                {"BB": {"usd_month": 900, "for": dict(made_for, **people)}}, {"BB": {}})), 1, people)


class TimeTest(unittest.TestCase):
    def test_good_ones(self):
        for good in ({}, {"move_by": None}, {"move_by": "2027-06"}, {"move_by": "2027-02-28", "date_fixed": True},
                     {"move_by": "2020-01"}, {"move_by": "2027-06", "date_fixed": False, "date_reason": "school"},
                     {"move_by": None, "date_fixed": False}, {"move_by": None, "date_fixed": None}):
            self.assertEqual(validate_answers(full(**good)), [], good)

    def test_too_late_is_a_code_list(self):
        self.assertEqual(validate_answers(full(too_late=["PT"])), [])
        self.assertEqual(len(validate_answers(full(too_late="PT"))), 1)
        self.assertEqual(len(validate_answers(full(too_late=["Portugal"]))), 1)

    def test_one_line_for_each_mistake(self):
        for bad in ({"move_by": "June 2027"}, {"move_by": "2027-13"}, {"move_by": "2027-02-30"}, {"move_by": 6},
                    {"move_by": "2027-6"}, {"date_fixed": True}, {"move_by": None, "date_fixed": True},
                    {"move_by": "2027-06", "date_fixed": "yes"}, {"move_by": "2027-06", "date_reason": 5}):
            self.assertEqual(len(validate_answers(full(**bad))), 1, bad)


class LiveCostsTest(unittest.TestCase):
    GOOD = {"usd_month": 1400, "city": "Kuala Lumpur", "read": "2026-12",
            "for": {"housing": "own_flat", "area": "modern", "food": "mixed", "transport": "taxi", "adults": 1,
                    "children": 0}}

    def test_good_and_bad(self):
        self.assertEqual(validate_live_costs({"BB": self.GOOD}, {"BB": {}}), [])
        for bad in ([], {"QQ": self.GOOD}, {"BB": 5}, {"BB": dict(self.GOOD, usd_month=0)},
                    {"BB": dict(self.GOOD, usd_month="1400")}, {"BB": dict(self.GOOD, **{"for": {}})},
                    {"BB": dict(self.GOOD, **{"for": dict(self.GOOD["for"], area="posh")})}):
            self.assertEqual(len(validate_live_costs(bad, {"BB": {}})), 1, bad)


class ValidateWeightsTest(unittest.TestCase):
    def test_unknown_key_is_a_problem(self):
        self.assertTrue(any("rule of law" in p for p in validate_weights({"rule of law": 100}, full())))

    def test_total_must_be_100(self):
        self.assertTrue(any("100" in p for p in validate_weights(weights(cost=90), full())))

    def test_declared_custom_key_is_allowed(self):
        a = full(custom_categories=[{"key": "pets", "label": "Pets", "importance": "very"}])
        self.assertEqual(validate_weights(weights(cost=90, **{"custom:pets": 10}), a), [])


class WhyMoveTest(unittest.TestCase):
    def test_every_reason_is_accepted(self):
        reasons = ["climate", "cost", "services", "rule_of_law", "safety", "jobs", "health", "schools"]
        self.assertEqual(validate_answers(answers(why_move=reasons, importance={k: "nice" for k in CATEGORY_KEYS})), [])


if __name__ == "__main__":
    unittest.main()
