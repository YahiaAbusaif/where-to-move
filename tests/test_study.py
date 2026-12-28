"""The study path: the key `study` in answers.json and everything that hangs on it."""

import copy
import datetime
import unittest

from tests.scoring_helpers import answers
from tests.study_helpers import STUDY, give_study_route, load, student, study_context
from wtm.compare import comparison_md
from wtm.constants import CATEGORY_KEYS, category_keys
from wtm.home import compared, home_numbers
from wtm.knockouts import must_fail, must_unknown, residence_gate, route_no_pr
from wtm.rarity import rarity
from wtm.scoring import counted_scores, household_cost, living_cost
from wtm.study import fees, flags, no_data, offer, parts, prepare, schemes_for, score, settle
from wtm.study_data import merge_facts, validate_study, validate_study_facts
from wtm.taxes import works_there
from wtm.validate import validate_answers, validate_weights
from wtm.weights import propose_weights


class SwitchTest(unittest.TestCase):
    def test_the_category_exists_only_with_the_key(self):
        self.assertEqual(category_keys({}), CATEGORY_KEYS)
        self.assertEqual(category_keys({"study": STUDY}), CATEGORY_KEYS + ("study",))
        weights = propose_weights(student())[0]
        self.assertEqual((weights["study"], weights["cost"]), (50, 50))
        self.assertEqual(validate_weights(weights, student()), [])
        self.assertTrue(validate_weights(weights, answers()))

    def test_complete_study_answers_are_valid(self):
        a = student(then="university", start="2027-09", work_years=2, learn_first=True, field_group="medicine")
        a["study"].update(other_fields=["statistics"], field_why="work", grade="3.2 of 4", background="BSc")
        self.assertEqual(validate_answers(a), [])

    def test_study_answers_are_checked(self):
        def problems(change=(), **top):
            a = dict(student(), **top)
            a["study"].update(change)
            return validate_answers(a)
        cases = (({"lead": None}, "study.lead"), ({"then": "balance"}, "study.then"), ({"funding": "loan"}, "study.funding"),
                 ({"start": "2027-13"}, "study.start"), ({"start": "2027-09-01"}, "study.start"),
                 ({"other_fields": "statistics"}, "study.other_fields"), ({"field": " "}, "study.field"),
                 ({"work_years": -1}, "study.work_years"), ({"learn_first": "yes"}, "study.learn_first"),
                 ({"wish": 1}, "study"))
        for change, word in cases:
            with self.subTest(change):
                found = problems(change)
                self.assertEqual(len(found), 1, found)
                self.assertTrue(found[0].startswith(word), found)
        for empty in ([], {}):
            self.assertIn("study: must be an object with lead, degree, field, funding and after",
                          validate_answers(dict(student(), study=empty)))
        a = student()
        del a["importance"]["study"]
        self.assertEqual(validate_answers(a), ["importance: missing for study"])
        a = answers(importance=dict.fromkeys(CATEGORY_KEYS, "nice") | {"study": "very"})
        self.assertEqual(validate_answers(a), ["importance: unknown category 'study'"])

    def test_full_funding_and_a_budget_do_not_go_together(self):
        a = student(funding="full")
        self.assertEqual(validate_answers(a), [])
        a.update(budget_usd=900)
        a["importance"]["cost"] = "must"
        self.assertEqual(len(validate_answers(a)), 1)
        self.assertEqual(validate_answers(settle(a)), [])
        self.assertEqual(a["budget_usd"], 900)
        self.assertEqual(len(validate_answers(student(funding="full", lead="budget"))), 1)
        plain = answers()
        self.assertIs(settle(plain), plain)

    def test_a_fixed_date_needs_the_start_of_the_degree(self):
        self.assertEqual(validate_answers(student(start="2027-09", date_fixed=True)), [])
        for a in (student(date_fixed=True), student(date_fixed=True, move_by="2027-09")):
            self.assertEqual(validate_answers(a), ["date_fixed: a fixed date needs study.start"])


class PrepareTest(unittest.TestCase):
    def test_prepare_leaves_others_alone(self):
        ctx = study_context()
        self.assertIs(prepare(ctx, {}), ctx)

    def test_the_permit_asks_for_the_money_of_the_study_facts(self):
        ctx = give_study_route(study_context(), "AA", 1000)
        for savings, flags in ((4000, ["route-funds:study:9000"]), (9000, [])):
            a = student(savings_usd=savings)
            there = prepare(ctx, a).countries["AA"]
            self.assertEqual(residence_gate("AA", there, a), (True, flags))
        self.assertIn("https://example.org", there["facts"]["residence_routes"]["source"])

    def test_an_unknown_amount_keeps_the_one_on_the_route(self):
        ctx = give_study_route(study_context(), "AA", 1000)
        ctx.study["AA"]["facts"]["proof_funds_usd"]["value"] = None
        there = prepare(ctx, student()).countries["AA"]
        self.assertEqual(there["facts"]["residence_routes"]["value"][-1]["min_funds_usd"], 1000)

    def test_somebody_who_earns_may_study_too(self):
        ctx = give_study_route(study_context(), "AA", 1000)
        a = student(income_source="remote_job", monthly_income_usd=2600, savings_usd=9000)
        self.assertEqual(residence_gate("AA", prepare(ctx, a).countries["AA"], a), (True, []))
        a["monthly_income_usd"] = 100
        self.assertEqual(residence_gate("AA", prepare(ctx, a).countries["AA"], a), (True, []))
        del a["study"]
        self.assertFalse(residence_gate("AA", ctx.countries["AA"], a)[0])

    def test_a_study_route_never_leads_to_residence_by_itself(self):
        ctx = give_study_route(study_context(), "AA", 1000, leads=True)
        self.assertFalse(route_no_pr("AA", ctx.countries["AA"], student()))
        self.assertTrue(route_no_pr("AA", prepare(ctx, student()).countries["AA"], student()))

    def test_the_loaded_data_does_not_change(self):
        ctx = give_study_route(study_context(), "AA", 1000, leads=True)
        before = copy.deepcopy((ctx.countries, ctx.study))
        prepare(ctx, student())
        self.assertEqual((ctx.countries, ctx.study), before)

    def test_study_facts_of_the_person_win_fact_by_fact(self):
        ctx = study_context()
        hours = {"value": 40, "date": "2026-12", "source": "read", "tier": "A"}
        merged = merge_facts(ctx.study, {"AA": {"facts": {"work_hours": hours}}, "DD": {"facts": {"work_hours": hours}}})
        self.assertEqual(merged["AA"]["facts"]["work_hours"]["value"], 40)
        self.assertEqual(merged["AA"]["facts"]["proof_funds_usd"]["value"], 9000)
        self.assertEqual(ctx.study["AA"]["facts"]["work_hours"]["value"], 10)
        self.assertEqual((no_data("DD", ctx.study), no_data("DD", merged)), (True, False))


def ready(a, change=None):
    """The prepared context, after `change` has touched the study facts by country and name."""
    ctx = study_context()
    for (code, name), value in (change or {}).items():
        ctx.study[code]["facts"][name]["value"] = value
    return prepare(ctx, a)


class FeesTest(unittest.TestCase):
    def both(self, code, **kw):
        a = student(**kw)
        ctx = ready(a)
        return offer(code, a, ctx), fees(code, a, ctx)

    def test_fees_follow_the_language(self):
        self.assertEqual(self.both("BB", languages=["en"]), ("some", (3000, 9000)))
        self.assertEqual(self.both("BB", languages=["pt", "en"]), ("widely", (0, 0)))
        self.assertEqual(self.both("BB", languages=["ja"]), ("none", None))
        self.assertEqual(self.both("BB", languages=["ja"], learn_first=True), ("learn", (0, 0)))
        self.assertEqual(self.both("BB", languages=["en"], degree="bachelor"), ("none", None))
        self.assertEqual(self.both("CC", languages=["en"], degree="bachelor", learn_first=True), ("none", None))
        self.assertEqual(self.both("DD"), (None, None))

    def test_a_named_passport_pays_the_fees_of_residents(self):
        for passports in (["CC"], ["DD", "CC"]):
            self.assertEqual(self.both("BB", nationalities=passports)[1], (500, 500))

    def test_an_own_passport_without_such_fees_is_unknown(self):
        self.assertEqual(self.both("BB", nationalities=["BB"]), ("some", None))

    def test_the_budget_holds_living_and_fees(self):
        ctx = ready(student())
        ctx.countries["BB"]["facts"]["cost_single_usd"]["value"] = 800
        there = ctx.countries["BB"]
        for budget, over in ((1000, True), (1050, False)):
            a = student(budget_usd=budget)
            self.assertEqual(living_cost("BB", there, a, ctx), 800)
            self.assertEqual(household_cost("BB", there, a, ctx), 1050)
            self.assertEqual(bool(must_fail("cost", "BB", there, a, ctx)), over)

    def test_no_fees_are_added(self):
        for kw in ({"funding": "full"}, {"field_group": "medicine"}, {"nationalities": ["BB"]}):
            a = student(**kw)
            ctx = ready(a)
            self.assertEqual(household_cost("BB", ctx.countries["BB"], a, ctx), 1500, kw)

    def test_a_verified_cost_score_does_not_hide_the_fees(self):
        self.assertEqual(counted_scores({"BB": {"cost": 9, "safety": 8}}, student()), {"BB": {"safety": 8}})

    def test_home_is_never_charged_fees(self):
        a = student(current_country="BB", nationalities=["DD"], why_move=["cost"])
        ctx = ready(a)
        self.assertIn("| Living cost for the household a month (USD) | 1,200 | 1,500 |", comparison_md(["AA"], a, ctx))
        self.assertEqual(compared("cost", "AA", ctx.countries["AA"], {}, a, ctx, home_numbers(a, ctx))[1:], (1200, 1500))


class ScoreTest(unittest.TestCase):
    def test_the_weights_of_the_parts(self):
        a = student()
        ctx = ready(a)
        self.assertEqual(parts("BB", a, ctx), {"language": (6, 1), "scholarships": (10, 1), "work": (10, 1),
                                               "university": (10, 1), "stay": (8, 1)})
        self.assertAlmostEqual(score("BB", a, ctx), 8.8)
        self.assertAlmostEqual(score("AA", a, ctx), (10 + 7 + 6 + 5 + 0) / 5)
        full = student(funding="full")
        self.assertEqual(parts("BB", full, ready(full)), {"language": (6, 1), "scholarships": (7, 2),
                                                          "university": (10, 1), "stay": (8, 1)})
        self.assertAlmostEqual(score("BB", full, ready(full)), (6 + 14 + 10 + 8) / 5)

    def test_what_leads_weighs_more(self):
        def weights(**kw):
            a = student(**kw)
            return {name: weight for name, (_points, weight) in parts("BB", a, ready(a)).items()}
        self.assertEqual(weights(lead="university", after="return"),
                         {"language": 1, "scholarships": 1, "work": 1, "university": 2})
        self.assertEqual(weights(lead="scholarship", funding="full"), {"language": 1, "scholarships": 3, "stay": 1})
        self.assertEqual(weights(lead="budget", then="scholarship", funding="self"),
                         {"language": 1, "scholarships": 1, "work": 1, "stay": 1})
        self.assertEqual(weights(lead="value", funding="self", then="university"),
                         {"language": 1, "work": 1, "university": 1, "stay": 1})

    def test_the_edges_of_work_and_stay(self):
        a = student()
        for hours, points in ((0, 0), (1, 3), (9, 3), (10, 6), (19, 6), (20, 10), (168, 10), (None, None)):
            self.assertEqual(parts("BB", a, ready(a, {("BB", "work_hours"): hours}))["work"][0], points, hours)
        for months, points in ((0, 0), (1, 2), (5, 2), (6, 5), (11, 5), (12, 8), (17, 8), (18, 10), (None, None)):
            facts = {("BB", "stay_after_months"): {"bachelor": 1, "master": months}}
            self.assertEqual(parts("BB", a, ready(a, facts))["stay"][0], points, months)

    def test_a_passport_without_limits(self):
        for passport in ("CC", "BB"):
            a = student(nationalities=[passport])
            found = parts("BB", a, ready(a, {("BB", "work_hours"): 0}))
            self.assertEqual((found["work"][0], found["stay"][0]), (10, 10))

    def test_no_limits_for_a_part_of_the_passports(self):
        record = dict(load("study")["countries"]["BB"]["facts"]["equal_treatment"]["value"], passports=["CC", "DD"],
                      no_limits=["CC"])
        for passport, points in (("CC", 10), ("DD", 0)):
            a = student(nationalities=[passport])
            ctx = ready(a, {("BB", "work_hours"): 0, ("BB", "equal_treatment"): record})
            self.assertEqual(parts("BB", a, ctx)["work"][0], points)
            self.assertEqual(fees("BB", a, ctx), (500, 500))

    def test_an_unknown_part_is_left_out_and_flagged(self):
        a = student()
        ctx = ready(a, {("BB", "work_hours"): None})
        self.assertAlmostEqual(score("BB", a, ctx), (6 + 10 + 10 + 8) / 4)
        self.assertIn("partial:study", flags("BB", a, ctx, 800))
        self.assertIsNone(score("BB", a, ready(a, {("BB", "teaching"): None})))

    def test_no_university_data_at_all(self):
        a = student()
        ctx = prepare(study_context(universities={}), a)
        self.assertIsNone(parts("BB", a, ctx)["university"][0])
        self.assertIsNotNone(score("BB", a, ctx))

    def test_a_field_without_an_area_takes_all_sciences(self):
        self.assertEqual(ready(student()).levels["BB"], 14)
        self.assertEqual(ready(student(field_area=None)).levels["BB"], 12)

    def test_the_flags(self):
        def found(living=800, **kw):
            code = kw.pop("code", "BB")
            a = student(**kw)
            return flags(code, a, ready(a), living)
        self.assertEqual(found(budget_usd=1100), ["fees-near-budget"])
        self.assertEqual(found(budget_usd=1040), [])
        self.assertEqual(found(budget_usd=1550), [])
        self.assertEqual(found(field_group="medicine", budget_usd=900), ["fees-live"])
        self.assertEqual(found(nationalities=["BB"], budget_usd=1550), ["no-known-scholarship", "unknown-fees"])
        self.assertEqual(found(languages=["ja"], learn_first=True, budget_usd=1550), ["learn-first"])
        self.assertEqual(found(code="AA", funding="full", current_country="CC"), ["no-known-scholarship"])
        self.assertNotIn("no-known-scholarship", found(code="AA", funding="self", current_country="CC"))

    def test_a_must_on_study_needs_wide_teaching(self):
        a = student(importance={"study": "must"})
        for facts, listed in (({}, ["AA"]), ({("BB", "teaching"): None}, ["AA", "BB"])):
            ctx = ready(a, facts)
            passed = [c for c in ("AA", "BB") if not must_fail("study", c, ctx.countries[c], a, ctx)]
            self.assertEqual(passed, listed)
            row = next(r for r in rarity(a, ctx)["alone"] if r["key"] == "study")
            self.assertEqual(row["label"], "degrees in a language you can study in are taught widely")
            # CC teaches in Japanese only. A country without study facts is not known.
            self.assertEqual(row["count"], len(listed))
            self.assertEqual(must_unknown("study", "BB", ctx.countries["BB"], a, ctx), bool(facts))

    def test_a_student_who_may_stay_is_taxed_on_a_local_salary(self):
        self.assertTrue(works_there(student(after="stay")) and works_there(student(after="open")))
        self.assertFalse(works_there(student(after="return")))
        self.assertFalse(works_there(student(after="stay", income_source="remote_job")))


class SchemesTest(unittest.TestCase):
    def keys(self, code="BB", today=None, **kw):
        a = student(**kw)
        ctx = ready(a)
        if today:
            ctx.today = today
        return tuple([s["key"] for s in part] for part in schemes_for(code, a, ctx))

    def test_a_scheme_says_whether_its_holder_may_work(self):
        scheme = dict(load("scholarships")[0])
        for value, problems in (("not_allowed", 0), ("limited", 0), ("allowed", 0), (None, 0), ("maybe", 1)):
            found = validate_study({}, [dict(scheme, work=value)], {}, load("country-groups"), study_context().countries, {})
            self.assertEqual(len([p for p in found if ".work:" in p]), problems, (value, found))

    def test_a_scheme_opens_to_groups(self):
        self.assertEqual(self.keys()[0], ["beta-full", "beta-part"])
        self.assertEqual(self.keys(funding="full")[0], ["beta-full"])
        self.assertEqual(self.keys(degree="bachelor")[0], ["beta-part"])
        self.assertEqual(self.keys(nationalities=["BB"])[0], [])
        self.assertEqual(self.keys(nationalities=["BB", "DD"])[0], ["beta-full", "beta-part"])
        self.assertEqual(self.keys("AA", current_country="CC")[0], [])
        self.assertEqual(self.keys("AA", current_country="CC", nationalities=["CC"])[0], ["alpha-full"])
        self.assertEqual(self.keys("AA")[0], ["resident"])

    def test_a_need_rules_out_only_what_is_known(self):
        who = {"code": "AA", "current_country": "CC", "nationalities": ["CC"]}
        self.assertEqual(self.keys(work_years=1, **who)[0], [])
        self.assertEqual(self.keys(work_years=2, **who)[0], ["alpha-full"])
        a = student()
        for needs, counts in (({"max_age": 35}, True), ({"max_age": 29}, False), ({"field_areas": ["health"]}, False),
                              ({"field_areas": ["maths_computing"]}, True)):
            ctx = ready(a)
            ctx.schemes = [dict(ctx.schemes[0], needs=needs)]
            self.assertEqual(bool(schemes_for("BB", a, ctx)[0]), counts, needs)
        a = student(field_area=None)
        self.assertEqual(len(schemes_for("BB", a, ctx)[0]), 1)

    def opens(self, a, needs=None, **rule):
        ctx = ready(a)
        base = {"groups": [], "add": ["CC"], "except": [], "by": "passport"}
        ctx.schemes = [dict(ctx.schemes[0], needs=needs or {}, open_to=dict(base, **rule))]
        return bool(schemes_for("BB", a, ctx)[0])

    def test_a_scheme_can_ask_for_the_passport_and_the_home(self):
        for passport, home, counts in (("CC", "CC", True), ("CC", "DD", False), ("DD", "CC", False)):
            self.assertEqual(self.opens(student(nationalities=[passport], current_country=home), by="both"), counts,
                             (passport, home))

    def test_a_passport_that_is_refused_rules_out_also_next_to_another(self):
        a = student(nationalities=["DD", "AA"], current_country="CC")
        self.assertTrue(self.opens(a, by="residence"))
        self.assertFalse(self.opens(a, by="residence", refused=["AA"]))

    def test_a_need_can_differ_by_degree(self):
        needs = {"max_age": {"bachelor": 25, "master": 35}}
        for degree, counts in (("bachelor", False), ("master", True)):
            a = student(degree=degree, age_band="30_44", nationalities=["CC"])
            ctx = ready(a)
            ctx.schemes = [dict(ctx.schemes[0], levels=["bachelor", "master"], needs=needs)]
            self.assertEqual(bool(schemes_for("BB", a, ctx)[0]), counts, degree)
        a = student(age_band="30_44")
        ctx = ready(a)
        ctx.schemes = [dict(ctx.schemes[0], needs={"max_age": {"bachelor": 25}})]
        self.assertTrue(schemes_for("BB", a, ctx)[0])

    def test_a_round_that_has_passed_does_not_count(self):
        both, late = (["beta-full", "beta-part"], []), (["beta-part"], ["beta-full"])
        fixed = {"start": "2027-09", "date_fixed": True}
        self.assertEqual(self.keys(today=datetime.date(2026, 10, 31), **fixed), both)
        self.assertEqual(self.keys(today=datetime.date(2026, 11, 1), **fixed), late)
        self.assertEqual(self.keys(today=datetime.date(2026, 12, 27), start="2027-09"), both)
        self.assertEqual(self.keys(today=datetime.date(2026, 12, 27), start="2028-09", date_fixed=True), both)


class StudyDataTest(unittest.TestCase):
    def check(self, change):
        ctx = study_context()
        parts = {"study": load("study"), "schemes": load("scholarships"), "universities": load("universities"),
                 "groups": load("country-groups")}
        change(parts)
        return validate_study(parts["study"], parts["schemes"], parts["universities"], parts["groups"], ctx.countries,
                              ctx.languages)

    def test_the_fixtures_are_valid(self):
        self.assertEqual(self.check(lambda parts: None), [])

    def test_the_finer_rules_of_a_scheme_are_valid(self):
        def change(parts):
            parts["schemes"][0].update(needs={"max_age": {"bachelor": 25, "master": 35}})
            parts["schemes"][0]["open_to"].update(by="both", refused=["AA"])
        self.assertEqual(self.check(change), [])

    def test_check_data_reports_each_broken_study_record(self):
        def fact(name, value):
            return lambda p: p["study"]["countries"]["AA"]["facts"][name].update(value=value)

        def entry(**kw):
            return lambda p: p["study"]["countries"]["AA"]["facts"]["teaching"]["value"]["master"][0].update(kw)

        def scheme(**kw):
            return lambda p: p["schemes"][0].update(kw)

        def opened(**kw):
            return lambda p: p["schemes"][0]["open_to"].update(kw)
        broken = {
            "low above high": entry(low=5000), "unknown language": entry(language="xx"), "offer": entry(offer="often"),
            "hours": fact("work_hours", 200), "teaching without master": fact("teaching", {"bachelor": []}),
            "stay as a number": fact("stay_after_months", 12), "years as null": fact("degree_years", "3"),
            "equal without passports": fact("equal_treatment", {"passports": [], "teaching": {"bachelor": [], "master": []},
                                                                "no_limits": True}),
            "no limits for somebody else": fact("equal_treatment", {
                "passports": ["CC"], "teaching": {"bachelor": [], "master": []}, "no_limits": ["DD"]}),
            "unknown fact": lambda p: p["study"]["countries"]["AA"]["facts"].update(rent=1),
            "missing date": lambda p: p["study"]["countries"]["AA"]["facts"]["work_hours"].pop("date"),
            "unknown country": lambda p: p["study"]["countries"].update(QQ={"facts": {}}),
            "unknown host": scheme(hosts=["QQ"]), "funding": scheme(funding="some"), "level": scheme(levels=["phd"]),
            "link without https": scheme(link="http://example.org"), "same key": scheme(key="beta-part"),
            "refused": opened(refused=["QQ"]), "need by degree": scheme(needs={"max_age": {"phd": 30}}),
            "need by degree, value": scheme(needs={"max_age": {"master": "old"}}),
            "need": scheme(needs={"height": 2}), "need area": scheme(needs={"field_areas": ["art"]}),
            "months": scheme(closes_before_start=30),
            "return": scheme(return_home="yes"),
            "unknown group": opened(groups=["friends"]), "nobody": opened(groups=[], add=[]), "by": opened(by="birth"),
            "group member": lambda p: p["groups"]["oda"]["members"].append("QQ"),
            "university without a number": lambda p: p["universities"]["universities"].append(["X", "AA"] + [None] * 6),
            "university short row": lambda p: p["universities"]["universities"].append(["X", "AA", 1]),
        }
        for name, change in broken.items():
            with self.subTest(name):
                self.assertEqual(len(self.check(change)), 1, self.check(change))

    def test_the_file_of_a_person(self):
        ctx = study_context()
        good = {"countries": {"AA": {"facts": {"work_hours": load("study")["countries"]["AA"]["facts"]["work_hours"]}}},
                "scholarships": load("scholarships")[:1]}

        def problems(facts):
            return validate_study_facts(facts, ctx.groups, ctx.countries, ctx.languages)
        self.assertEqual(problems(good), [])
        self.assertEqual(problems({"countries": {}}), [])
        self.assertEqual(len(problems([])), 1)
        self.assertEqual(len(problems({"countries": {}, "more": 1})), 1)
        self.assertEqual(len(problems({"countries": {"AA": {"facts": {"work_hours": 20}}}})), 1)


if __name__ == "__main__":
    unittest.main()
