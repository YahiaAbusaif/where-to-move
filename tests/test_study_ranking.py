"""How the ranking, its explanation and its files change for somebody who wants a degree abroad."""

import datetime
import json
import tempfile
import unittest
from pathlib import Path

from tests.scoring_helpers import answers, context
from tests.study_helpers import give_study_route, student, study_context
from wtm.compare import comparison_md
from wtm.explain import explain_md
from wtm.rank import NO_PR_REASON, rank, write_outputs
from wtm.rarity import rarity, rarity_md
from wtm.study import prepare
from wtm.study_data import merge_facts
from wtm.timing import time_lines
from wtm.weights import propose_weights
from wtm.whatif import parse_changes, what_if_md

COST_FIRST = {"cost": 90, "study": 10}


def world(study=None, **facts):
    """Both countries have a study route. `facts` are stored values of BB in countries.json."""
    ctx = study_context()
    # Its only host is AA, and most tests need a country without a scheme.
    ctx.schemes = [s for s in ctx.schemes if s["key"] != "resident"]
    for code in ("AA", "BB"):
        give_study_route(ctx, code, 1000)
    for name, value in facts.items():
        ctx.countries["BB"]["facts"][name] = {"value": value, "date": "2026-12", "source": "test", "tier": "A"}
    for (code, name), value in (study or {}).items():
        ctx.study[code]["facts"][name]["value"] = value
    return ctx


def person(**kw):
    return student(**dict({"auto_exclusions_kept": ["CC"], "budget_usd": 1600, "savings_usd": 20000}, **kw))


def run(a, ctx=None, weights=None):
    return rank(a, weights or propose_weights(a)[0], prepare(ctx or world(), a))


def order(result):
    return [row.code for row in result.ranked]


def reason(result, code):
    return next((r.reason for r in result.removed if r.code == code), None)


def files(a, ctx=None, weights=None):
    ctx = prepare(ctx or world(), a)
    with tempfile.TemporaryDirectory() as folder:
        write_outputs(rank(a, weights or propose_weights(a)[0], ctx), Path(folder), ctx, a)
        return ((Path(folder) / "ranking.md").read_text(encoding="utf-8"),
                json.loads((Path(folder) / "ranking.json").read_text(encoding="utf-8")))


def explained(code, a, ctx=None, weights=None):
    return explain_md([code], a, weights or propose_weights(a)[0], prepare(ctx or world(), a))


class LeadTest(unittest.TestCase):
    def test_each_lead_starts_somewhere_else(self):
        found = {lead: run(person(lead=lead), weights=COST_FIRST)
                 for lead in ("scholarship", "budget", "university", "balance", "value")}
        self.assertEqual(order(found["scholarship"]), ["BB"])
        self.assertEqual(reason(found["scholarship"], "AA"), "no scholarship on file is open to you")
        self.assertEqual(found["scholarship"].knockout_counts["study_scholarship"], 1)
        self.assertEqual(order(found["budget"]), ["AA"])
        self.assertEqual(reason(found["budget"], "BB"), "living and fees above what you can spend")
        self.assertEqual(found["budget"].knockout_counts["study_budget"], 1)
        self.assertEqual(order(found["university"]), ["BB", "AA"])
        self.assertLess(found["university"].ranked[0].total, found["university"].ranked[1].total)
        for lead in ("balance", "value"):
            self.assertEqual(order(found[lead]), ["AA", "BB"], lead)

    def test_a_language_nobody_teaches_in_leaves_a_country_out_for_every_lead(self):
        for lead in ("scholarship", "university", "balance"):
            result = run(person(lead=lead))
            self.assertEqual(reason(result, "CC"), "no degree taught in a language you can study in")
            self.assertEqual(result.knockout_counts["study_language"], 1)

    def test_an_unknown_cost_stays_with_lead_budget(self):
        self.assertIn("BB", order(run(person(lead="budget"), world(cost_single_usd=None))))

    def test_then_orders_what_the_lead_leaves_equal(self):
        self.assertEqual(order(run(person(funding="self", then="university"), weights={"cost": 0, "study": 0})), ["BB", "AA"])
        ctx = world()
        ctx.schemes = [dict(s, hosts=["AA", "BB"]) for s in ctx.schemes if s["key"] == "beta-part"]
        self.assertEqual(order(run(person(lead="scholarship"), ctx, COST_FIRST)), ["AA", "BB"])
        self.assertEqual(order(run(person(lead="scholarship", then="university"), ctx, COST_FIRST)), ["BB", "AA"])
        self.assertEqual(order(run(person(lead="scholarship", then="budget"), ctx, {"study": 100})), ["AA", "BB"])

    def test_a_country_without_study_data_is_one_group(self):
        ctx = world()
        facts = ctx.study.pop("BB")
        for kept in ([], ["BB"]):
            result = run(person(kept_countries=kept), ctx)
            self.assertEqual(reason(result, "BB"), "no study data here")
            self.assertEqual(result.knockout_counts["study_no_data"], 1)
        some = {"BB": {"facts": {"teaching": facts["facts"]["teaching"]}}}
        ctx.study = merge_facts(ctx.study, some)
        row = next(r for r in run(person(), ctx).ranked if r.code == "BB")
        self.assertIn("partial:study", row.flags)

    def test_a_kept_country_comes_back(self):
        self.assertIn("AA", order(run(person(lead="scholarship", kept_countries=["AA"]))))

    def test_full_funding_with_nothing_of_their_own(self):
        a = person(lead="scholarship", funding="full", savings_usd=0)
        row = run(a).ranked[0]
        self.assertEqual((row.code, row.cost), ("BB", 1500))
        self.assertNotIn("over-budget", row.flags)


class AfterTest(unittest.TestCase):
    def row(self, code="BB", ctx=None, **kw):
        a = person(importance={"residence": "very", "citizenship": "nice"}, **kw)
        return next(r for r in run(a, ctx).ranked if r.code == code)

    def test_graduates_who_may_stay_are_not_capped_at_two(self):
        # BB: 12 months after a master's and a path of 5 years, which scores 8.
        self.assertEqual(self.row().scores["residence"], 6)
        self.assertEqual(self.row(ctx=world(pr_years=0)).scores["residence"], 5)
        self.assertEqual(self.row(ctx=world(pr_years=12)).scores["residence"], 3)
        self.assertEqual(self.row(after="return").scores["residence"], 2)
        self.assertEqual(self.row("AA").scores["residence"], 2)
        self.assertIn("route-after-study", self.row().flags)
        self.assertNotIn("route-no-pr", self.row().flags)
        self.assertIn("route-no-pr", self.row(after="return").flags)
        self.assertEqual(self.row(ctx=world(pr_path=False)).scores["residence"], 0)

    def test_a_residence_must_keeps_the_path_after_study(self):
        for after, listed in (("stay", ["BB"]), ("open", ["BB"]), ("return", [])):
            a = person(after=after, importance={"residence": "must"})
            ctx = prepare(world(), a)
            self.assertEqual(order(run(a)), listed, after)
            self.assertEqual(rarity(a, ctx)["livable"], len(listed), after)
            self.assertEqual(f"residence: {NO_PR_REASON}" in explained("BB", a), not listed, after)

    def test_the_count_of_very_important_wishes_follows_the_score(self):
        a = person(importance={"residence": "very", "study": "none", "cost": "none"})
        found = rarity(a, prepare(world(), a))["very"]
        self.assertEqual(found["count"], 0)

    def test_stay_and_return_give_another_order(self):
        better = {("AA", "stay_after_months"): {"bachelor": 24, "master": 24},
                  ("BB", "stay_after_months"): {"bachelor": 0, "master": 0},
                  ("AA", "work_hours"): 20}
        ctx = world(better)
        ctx.schemes = []
        ctx.universities = dict(ctx.universities, universities=[["Alpha", "AA", 8, None, None, 6, None, None],
                                                                ["Beta", "BB", 9, None, None, 9, None, None]])
        a = person(funding="self", lead="university", then="balance")
        weights = {"study": 100}
        stay, back = (run(dict(a, study=dict(a["study"], lead="balance", then=None, after=after)), ctx, weights)
                      for after in ("stay", "return"))
        self.assertEqual(order(stay)[0], "AA")
        a["study"].update(lead="balance", then=None)
        text = explained("BB", a, ctx, weights)
        self.assertIn("stay 0", text)
        self.assertNotIn("stay 0", explained("BB", dict(a, study=dict(a["study"], after="return")), ctx, weights))
        self.assertNotEqual({r.code: r.total for r in stay.ranked}, {r.code: r.total for r in back.ranked})


class FilesTest(unittest.TestCase):
    def test_the_section_and_the_json_key_only_with_study(self):
        text, stored = files(person(start="2027-09", date_fixed=True))
        self.assertLess(text.index("## Study"), text.index("## Ranking"))
        self.assertIn("Master's in data science, funding: part of the money, starting from: a balance of everything.", text)
        self.assertIn("Ordered by total. 1 of 3 countries with study data has a scholarship on file that you may apply "
                      "for.", text)
        self.assertIn("Schemes across many countries: Worldwide (usually closes 8 months before the start).", text)
        self.assertIn("Next round, closed for September 2027: Beta Full (Betaland).", text)
        # (1500 x 12 + 3000) x 2 years
        self.assertIn("| 1 | Betaland |", text)
        self.assertIn("| 1,500 | 3,000 to 9,000 | 42,000 | English (some) | Beta Part (partial) | 12,000 | "
                      "20 hours a week | 12 months | 14.0 |", text)
        self.assertEqual([r["code"] for r in stored["study"]["rows"]], [r["code"] for r in stored["ranked"]])
        a, ctx = answers(importance={"cost": "very"}), context()
        with tempfile.TemporaryDirectory() as folder:
            write_outputs(rank(a, {"cost": 100}, ctx), Path(folder), ctx, a)
            self.assertNotIn("Study", (Path(folder) / "ranking.md").read_text(encoding="utf-8"))
            self.assertNotIn("study", json.loads((Path(folder) / "ranking.json").read_text(encoding="utf-8")))

    def test_the_section_of_a_passport_without_limits_and_of_full_funding(self):
        text, _stored = files(person(nationalities=["CC"], funding="full"))
        self.assertIn("| 1,500 | 500 | 36,000 | English (some) | Beta Full (full) | not asked | no limit | no limit |", text)

    def test_work_only_on_campus_or_in_breaks_does_not_read_as_no_work(self):
        ctx = world()
        ctx.study["BB"]["facts"]["work_hours"]["value"] = 0
        self.assertIn("| none off campus | 12 months |", files(person(), ctx)[0])

    def test_a_scholarship_that_forbids_work_says_so(self):
        ctx = world()
        ctx.schemes = [dict(s, work="not_allowed") for s in ctx.schemes]
        text = files(person(), ctx)[0]
        self.assertIn("Beta Part (partial, no paid work)", text)
        self.assertIn("| Work alongside |", text)
        self.assertIn("| not allowed |", text)
        self.assertIn("| not stated, ask |", files(person())[0])

    def test_a_scholarship_that_asks_to_go_home_says_so(self):
        ctx = world()
        ctx.schemes = [dict(s, return_home=True) for s in ctx.schemes]
        note = "You want to stay after the degree: a scheme marked \"go home after\" asks you to leave when it ends."
        text = files(person(after="stay"), ctx)[0]
        self.assertIn("Beta Part (partial, go home after)", text)
        self.assertIn(note, text)
        self.assertNotIn(note, files(person(after="open"), ctx)[0])
        self.assertNotIn("go home after", files(person(after="return"), ctx)[0])
        self.assertNotIn("go home after", files(person(after="stay"))[0])

    def test_a_round_that_is_over_is_named_for_somebody_who_can_wait(self):
        line = "Usually closed by now for September 2027, a later start reaches the next round: Beta Full (Betaland)."
        ctx = world()
        ctx.today = datetime.date(2026, 11, 1)
        text = files(person(start="2027-09", date_fixed=False), ctx)[0]
        self.assertIn(line, text)
        self.assertIn("Beta Full (full)", text)
        ctx.today = datetime.date(2026, 11, 1)
        self.assertNotIn("Usually closed by now", files(person(start="2027-09", date_fixed=True, move_by="2027-09"), ctx)[0])
        ctx.today = datetime.date(2026, 11, 1)
        self.assertNotIn("Usually closed by now", files(person(start=None, date_fixed=None), ctx)[0])

    def test_a_closed_round_of_a_scheme_for_many_countries(self):
        for fixed, line in ((True, "Next round, closed for September 2027: Worldwide (several countries)."),
                            (False, "a later start reaches the next round: Worldwide (several countries).")):
            ctx = world()
            ctx.schemes, ctx.today = [s for s in ctx.schemes if s["key"] == "worldwide"], datetime.date(2027, 3, 1)
            text, stored = files(person(start="2027-09", date_fixed=fixed, move_by="2027-09"), ctx)
            self.assertIn(line, text)
            self.assertEqual([s["key"] for s in stored["study"]["many"]], [] if fixed else ["worldwide"])
            self.assertEqual("Schemes across many countries" in text, not fixed)

    def test_the_university_table_leaves_out_what_is_already_out(self):
        everything = files(person(lead="university"))[0]
        self.assertIn("| Beta University |", everything)
        for out in ({"blacklist": ["BB"]}, {"route_failed": ["BB"]}):
            self.assertNotIn("| Beta University |", files(person(lead="university", **out))[0], out)

    def test_the_cost_until_graduation_says_that_a_full_scholarship_pays_the_fees(self):
        full = "Until graduation counts living alone, because a full scholarship pays the fees,"
        self.assertIn(full, files(person(funding="full"))[0])
        self.assertNotIn(full, files(person())[0])

    def test_medicine_says_what_the_table_does_not_know(self):
        note = "Medicine is not in these figures: its fees, its language of teaching and its admission are its own."
        self.assertIn(note, files(person(field_group="medicine"))[0])
        self.assertNotIn(note, files(person())[0])

    def test_a_section_without_any_ranked_country(self):
        text, stored = files(person(languages=["fa"]))
        self.assertIn("## Study", text)
        self.assertEqual(stored["study"]["rows"], [])

    def test_the_universities_are_listed_when_they_lead(self):
        text, stored = files(person(lead="university"))
        self.assertIn("Ordered by university level, then total.", text)
        self.assertIn("| Côte University | Côte Test | 20.0 | your current country |", text)
        self.assertIn("| Beta University | Betaland | 16.0 | number 1 |", text)
        self.assertIn("This measures research in broad fields, not teaching. A university that is not here is not in "
                      "the data, which says nothing about it.", text)
        self.assertEqual(len(stored["study"]["universities"]), 6)
        self.assertNotIn("This measures research", files(person())[0])
        ctx = world()
        del ctx.study["BB"]
        self.assertIn("| Beta University | Betaland | 16.0 | no study data, I can look it up |",
                      files(person(then="university"), ctx)[0])

    def test_every_cost_label_says_what_it_counts(self):
        a = person(budget_usd=1550)
        text, _stored = files(a)
        self.assertIn("| Rank | Country | Total | Living and fees a month (USD) |", text)
        self.assertIn("living and fees for your household within 1,550 USD", text)
        self.assertIn("Living and fees for the household: 1,750 USD a month", explained("BB", a))
        self.assertIn("Living and fees within your budget of 1,550 USD", rarity_md(rarity(a, prepare(world(), a))))
        out = what_if_md(a, propose_weights(a)[0], parse_changes(["budget_usd=1900"]), world(), {})
        self.assertIn("| Of those, living and fees within the budget |", out)
        must = person(importance={"cost": "must"})
        self.assertIn("living and fees of your household within 1,600 USD",
                      rarity_md(rarity(must, prepare(world(), must))))
        for unknown in (person(field_group="medicine"), person(nationalities=["BB"])):
            self.assertIn("1,500 (living only, fees not known)", files(unknown)[0])
            self.assertIn("1,500 USD a month (living only, fees not known)", explained("BB", unknown))
        self.assertIn("| Living cost a month (USD) |", files(person(funding="full"))[0])

    def test_the_way_of_living_is_compared_with_the_fees_in_it(self):
        a = person(lifestyle={"housing": "own_flat", "area": "ordinary", "food": "mixed", "transport": "public",
                              "flex": "keep"})
        self.assertIn("The way you want to live, with the fees, costs about", files(a)[0])
        full = dict(person(funding="full"), lifestyle=a["lifestyle"])
        self.assertIn("The way you want to live costs about", files(full)[0])

    def test_the_level_of_universities_puts_the_ranking_before_the_budget(self):
        a = person(lead="university")
        self.assertIn("The ranking comes first: you start from the level of the universities.",
                      files(a, weights=COST_FIRST)[0])

    def test_time_uses_the_start_of_the_degree(self):
        today = datetime.date(2026, 12, 27)
        self.assertEqual(time_lines(person(start="2027-09", date_fixed=True), today),
                         ["Time: starts September 2027, the date is fixed. Closing dates and permits are checked live."])
        self.assertIn("you would wait", time_lines(person(start="2027-09", date_fixed=False), today)[0])
        self.assertIn("already past", time_lines(person(start="2026-09"), today)[0])

    def test_the_comparison_has_the_rows_of_a_student(self):
        a = person(importance={"residence": "very"})
        text = comparison_md(["BB"], a, prepare(world(), a))
        self.assertIn("| Fees a year (USD) | 3,000 to 9,000 | no data | not compared |", text)
        self.assertIn("| Work in term | 20 hours a week | no data | not compared |", text)
        self.assertIn("| Stay after the degree | 12 months | no data | not compared |", text)
        self.assertIn("| Money to show (USD) | 12,000 | no data | not compared |", text)
        self.assertIn("| Years to permanent residence | 5, after study and a job |", text)
        now = comparison_md(["BB"], a, prepare(world(pr_years=0), a))
        self.assertIn("| Years to permanent residence | after study and a job |", now)


class ExplainTest(unittest.TestCase):
    def test_explain_shows_the_parts_of_study(self):
        text = explained("BB", person())
        for part in ("language 6 (English some, 2026-12, A)", "scholarships 10 (Beta Full, Beta Part)",
                     "work 10 (20 hours a week, 2026-12, A)", "university 10 (14.0% in the top 10%)",
                     "stay 8 (12 months, 2026-12, A)"):
            self.assertIn(part, text)
        self.assertIn("living 1,500 and fees 250", text)

    def test_explain_does_not_say_minus_points_behind(self):
        text = explained("AA", person(lead="university"), weights=COST_FIRST)
        self.assertIn("Number 2 of 2, ordered by university level, then total,", text)
        self.assertNotIn("points behind", text)
        self.assertIn("Betaland is number 1", text)

    def test_explain_of_a_country_without_study_data(self):
        ctx = world()
        del ctx.study["BB"]
        text = explained("BB", person(), ctx)
        self.assertIn("- no study data here", text)
        self.assertIn("study-facts.json", text)
        self.assertNotIn("If you keep it anyway", text)

    def test_a_failed_check_names_the_file_of_the_search(self):
        self.assertIn("see study-options.md", explained("BB", person(route_failed=["BB"])))

    def test_rarity_counts_what_the_study_answers_leave_out(self):
        a = person(lead="scholarship")
        text = rarity_md(rarity(a, prepare(world(), a)))
        self.assertIn("1 with no degree in a language you can study in", text)
        self.assertIn("1 with no scholarship on file that is open to you", text)

    def test_what_if_moves_between_funding_values(self):
        a = person(lead="scholarship")
        for value in ("full", "self"):
            text = what_if_md(a, propose_weights(a)[0], parse_changes([f"study.funding={value}"]), world(), {})
            self.assertIn(f"- study.funding: partial to {value}", text)
            self.assertIn("The points are split again" if value == "full" else "# What if", text)


if __name__ == "__main__":
    unittest.main()
