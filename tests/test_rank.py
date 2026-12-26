import copy
import json
import pathlib
import tempfile
import unittest

from tests.scoring_helpers import answers, context, free_movement
from wtm import knockouts
from wtm.constants import CATEGORY_KEYS
from wtm.rank import Row, facts_used, rank, which_list_first, write_outputs
from wtm.weights import propose_weights


def build(**overrides):
    ctx = context()
    ee = copy.deepcopy(ctx.countries["BB"])
    ee["name"] = "Côte Removed"
    ee["facts"]["cost_single_usd"]["value"] = 3500
    ctx.countries["EE"] = ee
    importance = {k: "nice" for k in CATEGORY_KEYS}
    importance.update(cost="must", economy="must")
    a = answers(
        nationalities=["ZZ"],
        current_country="AA",
        blacklist=["BB"],
        auto_exclusions_kept=["CC"],
        importance=importance,
        budget_usd=3000,
        stay="over_5y",
        income_source="remote_job",
        monthly_income_usd=3000,
    )
    a.update(overrides)
    weights, _ = propose_weights(a)
    return a, weights, ctx


def by_code(result, code):
    return next(r for r in result.ranked if r.code == code)


class RankTest(unittest.TestCase):
    def setUp(self):
        self.a, self.w, self.ctx = build()
        self.result = rank(self.a, self.w, self.ctx)

    def test_blacklist_and_current_country_removed(self):
        codes = [r.code for r in self.result.removed]
        self.assertIn("BB", codes)
        self.assertIn("AA", codes)

    def test_must_failure_counted(self):
        self.assertEqual(self.result.knockout_counts["cost"], 1)
        removed = {r.code: r.reason for r in self.result.removed}
        self.assertIn("budget", removed["EE"])

    def test_missing_fact_neutral_and_flagged(self):
        row = by_code(self.result, "CC")
        self.assertEqual(row.scores["economy"], 5.0)
        self.assertIn("missing:economy", row.flags)

    def test_must_on_missing_fact_keeps_country(self):
        self.assertIn("unknown-must:economy", by_code(self.result, "CC").flags)

    def test_route_flag_carried(self):
        self.assertIn("unknown-route", by_code(self.result, "CC").flags)

    def test_stale_fact_flagged_on_row(self):
        self.assertIn("stale:cpi", by_code(self.result, "CC").flags)

    def test_must_fail_beats_missing_fact(self):
        ctx = context()
        ff = copy.deepcopy(ctx.countries["BB"])
        ff["facts"]["homicide_rate"]["value"] = 9
        del ff["facts"]["political_stability_pct"]
        ctx.countries["FF"] = ff
        importance = {k: "nice" for k in CATEGORY_KEYS}
        importance["safety"] = "must"
        a = answers(nationalities=["ZZ"], current_country="AA", importance=importance, stay="over_5y")
        weights, _ = propose_weights(a)
        result = rank(a, weights, ctx)
        self.assertIn("FF", [r.code for r in result.removed])
        self.assertEqual(result.knockout_counts["safety"], 1)

    def test_old_data_flag(self):
        a, w, ctx = build(current_country="DD", blacklist=[], auto_exclusions_kept=[])
        a["importance"]["safety"] = "very"
        w, _ = propose_weights(a)
        result = rank(a, w, ctx, verified={})
        self.assertIn("old-data:homicide_rate", by_code(result, "AA").flags)
        self.assertNotIn("old-data:homicide_rate", by_code(result, "BB").flags)
        write_outputs(result, self._tmp(), ctx)
        text = (self._tmp() / "ranking.md").read_text(encoding="utf-8")
        self.assertIn("Old data used (data year more than 5 years back): 1 kinds", text)

    def _tmp(self):
        if not hasattr(self, "_dir"):
            self._dir = pathlib.Path(tempfile.mkdtemp())
        return self._dir

    def test_unchosen_service_not_flagged(self):
        ctx = context()
        ctx.countries["BB"]["facts"]["schools_index"] = {"value": 7, "date": "2020-01", "source": "t", "tier": "A"}
        ctx.countries["BB"]["facts"]["healthcare_index"] = {"value": 7, "date": "2026-02", "source": "t", "tier": "A"}
        importance = {k: "none" for k in CATEGORY_KEYS}
        importance["services"] = "very"
        a = answers(nationalities=["ZZ"], current_country="AA", importance=importance, services=["healthcare"])
        weights, _ = propose_weights(a)
        row = by_code(rank(a, weights, ctx), "BB")
        self.assertNotIn("stale:schools_index", row.flags)

    def test_facts_used_services(self):
        a = answers(services=["healthcare"])
        self.assertEqual(facts_used("services", a), ("healthcare_index",))
        self.assertEqual(len(facts_used("services", answers())), 4)
        self.assertEqual(facts_used("safety", a), ("homicide_rate", "conflict_risk", "political_stability_pct"))

    def test_facts_used_justice_and_health_costs(self):
        self.assertEqual(facts_used("rule_of_law", answers(justice=["speech"])), ("voice_score",))
        self.assertEqual(facts_used("rule_of_law", answers(justice=["same_law", "corruption"])),
                         ("cpi", "wgi_rule_of_law", "equal_law_index"))
        self.assertEqual(len(facts_used("rule_of_law", answers())), 4)
        a = answers(services=["healthcare"], health_costs=True)
        self.assertEqual(facts_used("services", a), ("healthcare_index", "out_of_pocket_pct"))
        a = answers(services=["schools"], health_costs=True)
        self.assertEqual(facts_used("services", a), ("schools_index",))

    def test_facts_used_family_citizenship(self):
        base = ("naturalization_years", "dual_citizenship")
        self.assertEqual(facts_used("citizenship", answers()), base)
        self.assertEqual(facts_used("citizenship", answers(family_citizenship=["husband", "birth", "children"])),
                         base + ("citizenship_by_birth", "children_follow", "spouse_follows"))
        self.assertEqual(facts_used("citizenship", answers(family_citizenship=["wife", "husband"])),
                         base + ("spouse_follows",))

    def test_family_citizenship_flag_skips_own_passport(self):
        a, _w, ctx = build(current_country="DD", blacklist=[], nationalities=["BB"])
        for code in ("AA", "BB"):
            ctx.countries[code]["facts"].pop("citizenship_by_birth", None)
        a["preferences"]["family_citizenship"] = ["birth"]
        weights, _ = propose_weights(a)
        result = rank(a, weights, ctx)
        self.assertIn("unknown-family-citizenship", by_code(result, "AA").flags)
        self.assertNotIn("unknown-family-citizenship", by_code(result, "BB").flags)

    def test_justice_flags_and_unknown_must_on_the_row(self):
        a, w, ctx = build(current_country="DD", blacklist=[])
        facts = ctx.countries["AA"]["facts"]
        for key, value in (("cpi", 60), ("wgi_rule_of_law", 63), ("equal_law_index", 0.1)):
            facts[key] = {"value": value, "date": "2026-02", "source": "t", "tier": "A"}
        facts.pop("voice_score", None)
        a["importance"]["rule_of_law"] = "must"
        a["preferences"]["justice"] = ["same_law", "speech"]
        w, _ = propose_weights(a)
        flags = by_code(rank(a, w, ctx), "AA").flags
        for flag in ("partial:rule_of_law", "sources-disagree:rule_of_law", "unknown-must:rule_of_law"):
            self.assertIn(flag, flags)

    def test_shared_zone_flag(self):
        a, w, ctx = build(stay="short_visits")
        result = rank(a, w, ctx)
        self.assertIn("shared-90-180:schengen", by_code(result, "CC").flags)
        a2, w2, ctx2 = build()
        self.assertFalse([f for f in by_code(rank(a2, w2, ctx2), "CC").flags if f.startswith("shared")])

    def test_verified_overrides(self):
        result = rank(self.a, self.w, self.ctx, verified={"CC": {"safety": 9.0}})
        self.assertEqual(by_code(result, "CC").scores["safety"], 9.0)

    def test_total_is_weighted_sum(self):
        row = by_code(self.result, "CC")
        expected = round(sum(self.w[k] * s / 10 for k, s in row.scores.items()), 1)
        self.assertEqual(row.total, expected)

    def test_no_facts_country_listed_as_no_data(self):
        self.assertIn("DD", self.result.no_data)

    def test_blacklisted_country_without_facts_is_removed_not_no_data(self):
        result = rank(*build(blacklist=["BB", "DD"]))
        self.assertNotIn("DD", result.no_data)
        self.assertIn("DD", [r.code for r in result.removed])

    def test_current_country_without_facts_is_removed_not_no_data(self):
        result = rank(*build(current_country="DD"))
        self.assertNotIn("DD", result.no_data)
        self.assertIn("DD", [r.code for r in result.removed])

    def test_kept_country_skips_must_filters_and_is_flagged(self):
        self.assertIn("EE", [r.code for r in self.result.removed])
        result = rank(*build(kept_countries=["EE"]))
        self.assertNotIn("EE", [r.code for r in result.removed])
        self.assertIn("kept-by-you", by_code(result, "EE").flags)

    def test_free_movement_keeps_the_country_and_its_scores(self):
        a, w, ctx = build(nationalities=["AA"], current_country="DD", blacklist=[], monthly_income_usd=0)
        self.assertIn("BB", [r.code for r in rank(a, w, ctx).removed])
        before = rank(dict(a, kept_countries=["BB"]), w, ctx)
        ctx.free_movement = free_movement()
        row = by_code(rank(a, w, ctx), "BB")
        self.assertIn("free-movement", row.flags)
        self.assertEqual(row.scores, by_code(before, "BB").scores)

    def test_route_no_pr_needs_residence_or_citizenship_weight(self):
        a, w, ctx = build(current_country="DD", blacklist=[])
        self.assertIn("route-no-pr", by_code(rank(a, w, ctx), "AA").flags)
        self.assertNotIn("route-no-pr", by_code(rank(a, w, ctx), "BB").flags)
        self.assertNotIn("route-no-pr", by_code(rank(a, w, ctx), "CC").flags)
        a["importance"].update(residence="none", citizenship="none")
        w, _ = propose_weights(a)
        self.assertNotIn("route-no-pr", by_code(rank(a, w, ctx), "AA").flags)

    def test_investor_only_flag_whatever_the_weights_and_for_a_kept_country(self):
        for overrides in ({}, {"kept_countries": ["BB"]}):
            a, w, ctx = build(current_country="DD", blacklist=[], savings_usd=300000, monthly_income_usd=0, **overrides)
            a["importance"].update(residence="none", citizenship="none")
            self.assertIn("investor-only", by_code(rank(a, w, ctx), "BB").flags, overrides)
            self.assertNotIn("investor-only", by_code(rank(dict(a, invest="yes"), w, ctx), "BB").flags, overrides)

    def test_over_budget_flag(self):
        a, w, ctx = build(budget_usd=2500)
        a["importance"]["cost"] = "nice"
        w, _ = propose_weights(a)
        self.assertIn("over-budget", by_code(rank(a, w, ctx), "CC").flags)
        self.assertNotIn("over-budget", by_code(rank(dict(a, budget_usd=2600), w, ctx), "CC").flags)
        self.assertIn("over-budget", by_code(rank(dict(a, budget_usd=2600, family="married"), w, ctx), "CC").flags)
        self.assertNotIn("over-budget", by_code(rank(a, w, ctx, verified={"CC": {"cost": 6}}), "CC").flags)
        a["importance"]["cost"] = "none"
        w, _ = propose_weights(a)
        self.assertNotIn("over-budget", by_code(rank(a, w, ctx), "CC").flags)

    def test_religious_restrictions_flag_and_cap(self):
        a, w, ctx = build(current_country="DD", blacklist=[], religion="muslim")
        ctx.countries["AA"]["facts"]["religious_restrictions"]["value"] = "high"
        a["preferences"]["religion_env"] = "practise_freely"
        self.assertNotIn("religious-restrictions", by_code(rank(a, w, ctx), "AA").flags)
        a["importance"]["religion"] = "must"
        w, _ = propose_weights(a)
        row = by_code(rank(a, w, ctx), "AA")
        self.assertIn("religious-restrictions", row.flags)
        self.assertEqual(row.scores["religion"], 3)

    def test_blacklist_wins_over_kept(self):
        result = rank(*build(kept_countries=["BB"]))
        self.assertIn("BB", [r.code for r in result.removed])

    def test_custom_must_removes_on_estimate(self):
        a, w, ctx = build(custom_categories=[{"key": "pets", "label": "Pet import rules", "importance": "must"}])
        result = rank(a, w, ctx, custom={"pets": {"CC": 3}})
        reasons = {r.code: r.reason for r in result.removed}
        self.assertIn("(estimate, unverified)", reasons["CC"])


class VisitLengthRankTest(unittest.TestCase):
    def build(self, *passports, **kw):
        kw = dict({"stay": "short_visits", "visit_days": 60}, **kw)
        return build(nationalities=list(passports), **kw)

    def flags(self, *passports, **kw):
        row = by_code(rank(*self.build(*passports, **kw)), "CC")
        return [f for f in row.flags if f.startswith(("short-visa", "unknown-visa"))]

    def test_flags_and_entry_score(self):
        row = by_code(rank(*self.build("BB")), "CC")
        self.assertIn("short-visa:30", row.flags)
        self.assertEqual(row.scores["entry"], 5)
        self.assertEqual(self.flags("GG"), [])
        self.assertEqual(self.flags("HH"), ["unknown-visa-length"])
        self.assertEqual(self.flags("BB", stay="over_5y"), [])

    def test_flag_stays_without_entry_weight_and_with_a_verified_score(self):
        a, _w, ctx = self.build("BB")
        a["importance"]["entry"] = "none"
        w, _ = propose_weights(a)
        self.assertIn("short-visa:30", by_code(rank(a, w, ctx), "CC").flags)
        a, w, ctx = self.build("BB")
        row = by_code(rank(a, w, ctx, verified={"CC": {"entry": 9}}), "CC")
        self.assertEqual(row.scores["entry"], 9)
        self.assertIn("short-visa:30", row.flags)

    def test_entry_must_fails_on_too_few_days(self):
        a, w, ctx = self.build("BB")
        a["importance"]["entry"] = "must"
        result = rank(a, w, ctx)
        reasons = {r.code: r.reason for r in result.removed}
        self.assertEqual(reasons["CC"], "entry: 30 days allowed, your visits are 60")
        self.assertEqual(result.knockout_counts["entry"], 1)

    def test_entry_must_keeps_an_unknown_length(self):
        a, w, ctx = self.build("HH")
        a["importance"]["entry"] = "must"
        self.assertIn("unknown-visa-length", by_code(rank(a, w, ctx), "CC").flags)

    def test_without_visit_days_nothing_changes(self):
        for stay in ("short_visits", "over_5y"):
            a, w, ctx = build(nationalities=["BB"], stay=stay)
            a["importance"]["entry"] = "must"
            self.assertNotIn("visit_days", a)
            with_days = rank(a, w, ctx)
            ctx.visa_days = {}
            self.assertEqual(with_days, rank(a, w, ctx), stay)
            self.assertEqual(by_code(with_days, "CC").scores["entry"], 10)
            self.assertFalse([f for r in with_days.ranked for f in r.flags if "visa" in f], stay)


class InfoDateTest(unittest.TestCase):
    """The date of a removal comes from the facts behind its reason."""

    def removal_date(self, values, must=None, **overrides):
        ctx = context()
        xx = copy.deepcopy(ctx.countries["BB"])
        dates = {"homicide_rate": "2020-01", "cpi": "2020-02", "healthcare_index": "2020-03"}
        for key, (value, date) in values.items():
            xx["facts"][key] = {"value": value, "date": date, "source": "t", "tier": "A"}
        for key, date in dates.items():
            if key not in values:
                xx["facts"][key]["date"] = date
        ctx.countries["XX"] = xx
        importance = {k: "nice" for k in CATEGORY_KEYS}
        if must:
            importance[must] = "must"
        a = answers(nationalities=["ZZ"], current_country="AA", importance=importance, **overrides)
        result = rank(a, {"cost": 100}, ctx)
        return next(r.info_date for r in result.removed if r.code == "XX")

    def test_quality_floor_takes_the_floor_facts(self):
        values = {"political_stability_pct": (10, "2025-05"), "wgi_rule_of_law": (10, "2025-06"),
                  "healthcare_index": (1, "2025-07")}
        self.assertEqual(self.removal_date(values), "2025-05")

    def test_floor_skips_a_basic_that_is_not_low(self):
        values = {"political_stability_pct": (90, "2025-05"), "wgi_rule_of_law": (10, "2025-06"),
                  "healthcare_index": (1, "2025-07"), "utilities_index": (1, "2025-08")}
        self.assertEqual(self.removal_date(values), "2025-06")

    def test_other_exclusions_take_their_fact(self):
        self.assertEqual(self.removal_date({"conflict_risk": ("active_war", "2025-01")}), "2025-01")
        self.assertEqual(self.removal_date({"sanctions_daily_life": (True, "2025-02")}), "2025-02")
        self.assertEqual(self.removal_date({"collapsed_services": (True, "2025-03")}), "2025-03")

    def test_justice_takes_the_facts_of_the_failed_part(self):
        values = {"voice_score": (1, "2025-04"), "equal_law_index": (0.1, "2025-09"),
                  "wgi_rule_of_law": (45, "2025-10")}
        self.assertEqual(self.removal_date(values, "rule_of_law", justice=["speech"]), "2025-04")
        self.assertEqual(self.removal_date(values, "rule_of_law", justice=["same_law"]), "2025-10")

    def test_safety_war_takes_the_conflict_date(self):
        values = {"conflict_risk": ("active_war", "2025-01")}
        date = self.removal_date(values, "safety", auto_exclusions_kept=["XX"])
        self.assertEqual(date, "2025-01")

    def test_services_take_the_low_service_date(self):
        values = {"schools_index": (1, "2025-11"), "healthcare_index": (9, "2025-07")}
        date = self.removal_date(values, "services", services=["healthcare", "schools"])
        self.assertEqual(date, "2025-11")

    def test_no_better_than_home_takes_the_facts_of_the_reasons_it_names(self):
        for reason, values in (
            ("safety", {"homicide_rate": (30, "2025-01"), "conflict_risk": ("tension", "2025-02")}),
            ("rule_of_law", {"cpi": (40, "2025-01"), "wgi_rule_of_law": (45, "2025-02")}),
            ("services", {"healthcare_index": (5, "2025-02"), "utilities_index": (5, "2025-01")}),
            ("schools", {"schools_index": (4, "2025-01")}),
        ):
            with self.subTest(reason):
                self.assertEqual(self.removal_date(values, why_move=[reason]), "2025-01")

    def test_no_better_than_home_skips_the_reasons_it_does_not_name(self):
        values = {"healthcare_index": (9, "2025-01"), "schools_index": (2, "2025-02"), "homicide_rate": (30, "2025-03")}
        self.assertEqual(self.removal_date(values, why_move=["health", "schools", "safety"]), "2025-02")


class OutputTest(unittest.TestCase):
    def test_all_removed_still_writes_ranking(self):
        # CC costs 2600 and EE 3500: a 2000 budget removes both by the cost must
        a, w, ctx = build(budget_usd=2000)
        result = rank(a, w, ctx)
        self.assertEqual(result.ranked, [])
        with tempfile.TemporaryDirectory() as d:
            ws = pathlib.Path(d)
            write_outputs(result, ws, ctx)
            text = (ws / "ranking.md").read_text(encoding="utf-8")
            self.assertIn("No country passed all the filters.", text)
            self.assertNotIn("must", text)
            self.assertIn("| cost | 2 |", text)

    def test_removed_block_replaced_not_duplicated(self):
        a, w, ctx = build()
        result = rank(a, w, ctx)
        with tempfile.TemporaryDirectory() as d:
            ws = pathlib.Path(d)
            write_outputs(result, ws, ctx)
            with open(ws / "removed.md", "a", encoding="utf-8") as f:
                f.write("\nmy note\n")
            write_outputs(result, ws, ctx)
            t = (ws / "removed.md").read_text(encoding="utf-8")
            self.assertEqual(t.count("<!-- rank.py start -->"), 1)
            self.assertIn("my note", t)
            self.assertIn("Côte Removed", t)
            self.assertTrue((ws / "ranking.json").exists())


class LinesUnderTheCountsTest(unittest.TestCase):
    """What ranking.md says right after the filter table."""

    def written(self, change=None, **overrides):
        a, w, ctx = build(blacklist=[], **overrides)
        a["importance"].update(cost="nice", economy="nice")
        if change:
            change(a, ctx)
        result = rank(a, w, ctx)
        with tempfile.TemporaryDirectory() as d:
            write_outputs(result, pathlib.Path(d), ctx)
            saved = json.loads((pathlib.Path(d) / "ranking.json").read_text(encoding="utf-8"))
            return (pathlib.Path(d) / "ranking.md").read_text(encoding="utf-8"), saved

    KEPT = "Automatic exclusions you kept that another filter leaves out:"

    def test_a_kept_country_that_stays_out_is_named_with_the_reason(self):
        def no_route(a, ctx):
            ctx.countries["CC"]["facts"]["residence_routes"] = {
                "value": [{"type": "study"}], "date": "2026-02", "source": "t", "tier": "A"}

        def over_budget(a, ctx):
            a["importance"]["cost"] = "must"
            a["budget_usd"] = 2000

        for change, reason in ((no_route, "no cached residence route fits your passport, income source and funds"), (over_budget, "cost: cost 2,600 USD")):
            with self.subTest(reason):
                md, saved = self.written(change)
                self.assertIn(f"{self.KEPT}\n\n- Gammaland: {reason}", md)
                self.assertEqual([r["code"] for r in saved["kept_out"]], ["CC"])

    def test_nothing_is_said_when_it_is_ranked_or_they_removed_it_themselves(self):
        self.assertNotIn(self.KEPT, self.written()[0])
        self.assertNotIn(self.KEPT, self.written(lambda a, ctx: a.update(blacklist=["CC"]))[0])
        self.assertNotIn(self.KEPT, self.written(lambda a, ctx: a.update(current_country="CC"))[0])

    def test_a_list_cut_short_by_the_home_rule_says_what_brings_countries_back(self):
        def low_schools(a, ctx):
            a["why_move"] = ["schools"]
            ctx.countries["AA"]["facts"]["schools_index"]["value"] = 9
            for code in ("BB", "EE"):
                ctx.countries[code]["facts"]["schools_index"] = {
                    "value": 3, "date": "2026-02", "source": "t", "tier": "A"}
        listed = len(self.written()[1]["ranked"])
        md, _saved = self.written(low_schools)
        self.assertIn(f"The rule on countries no better than home left out 2 and leaves {listed - 2}. "
                      f"Without schools among the reasons for moving the list has {listed}.", md)
        self.assertNotIn("The rule on countries no better than home", self.written()[0])


class DualCitizenshipFlagTest(unittest.TestCase):
    def flags(self, value, keep=True, level="nice", code="BB", **overrides):
        a, _, ctx = build(blacklist=[], **overrides)
        a["importance"]["citizenship"] = level
        a["preferences"]["keep_nationality"] = keep
        ctx.countries[code]["facts"]["dual_citizenship"]["value"] = value
        row = by_code(rank(a, propose_weights(a)[0], ctx), code)
        return [f for f in row.flags if f.startswith("dual-citizenship")]

    def test_flag_names_the_value(self):
        for value in ("restricted", "no"):
            for level in ("nice", "very"):
                self.assertEqual(self.flags(value, level=level), [f"dual-citizenship:{value}"])
        self.assertEqual(self.flags("restricted", level="must"), ["dual-citizenship:restricted"])
        self.assertEqual(self.flags("yes"), [])

    def test_only_when_asked(self):
        self.assertEqual(self.flags("no", keep=False), [])
        self.assertEqual(self.flags("no", level="none"), [])
        self.assertEqual(self.flags("no", nationalities=["BB"]), [])

    def test_a_must_still_removes(self):
        a, _, ctx = build(blacklist=[])
        a["importance"]["citizenship"] = "must"
        a["preferences"]["keep_nationality"] = True
        ctx.countries["BB"]["facts"]["dual_citizenship"]["value"] = "no"
        removed = {r.code: r.reason for r in rank(a, propose_weights(a)[0], ctx).removed}
        self.assertIn("dual nationality is not allowed", removed["BB"])



class WithinBudgetTest(unittest.TestCase):
    """The cheapest way to see that a list is over the budget: a section of those that are not."""

    def result(self, budget, level="very", **overrides):
        a, _w, ctx = build(budget_usd=budget, auto_exclusions_kept=["CC"], blacklist=[], **overrides)
        a["importance"].update(cost=level, economy="nice")
        weights, _ = propose_weights(a)
        return rank(a, weights, ctx), ctx

    def markdown(self, result, ctx):
        with tempfile.TemporaryDirectory() as d:
            write_outputs(result, pathlib.Path(d), ctx)
            return (pathlib.Path(d) / "ranking.md").read_text(encoding="utf-8")

    def test_lists_the_known_ones_within_it_with_their_rank(self):
        result, ctx = self.result(1600)
        ranks = {r.code: i for i, r in enumerate(result.ranked, 1)}
        self.assertEqual([(w["code"], w["rank"], w["cost"]) for w in result.within_budget],
                         [("BB", ranks["BB"], 1500)])
        md = self.markdown(result, ctx)
        self.assertIn("## Within your budget", md)
        self.assertIn(f"| {ranks['BB']} | Betaland |", md.split("## Within your budget")[1])

    def test_says_when_none_fits(self):
        result, ctx = self.result(100)
        self.assertEqual(result.within_budget, [])
        self.assertIn("No ranked country with a living cost on file is within your budget of 100 USD a month.",
                      self.markdown(result, ctx))

    def test_left_out_when_nothing_is_over_or_cost_is_not_a_wish(self):
        for budget, level in ((9000, "very"), (1600, "must"), (1600, "none")):
            result, ctx = self.result(budget, level)
            self.assertIsNone(result.within_budget, (budget, level))
            self.assertNotIn("## Within your budget", self.markdown(result, ctx))


class WhichListFirstTest(unittest.TestCase):
    """The rows within the budget lead only when the first of them is close to the first of the ranking."""

    def order(self, *rows, budget=700, **overrides):
        ranked = [Row(name[:2].upper(), name, total, {}, cost=cost) for name, total, cost in rows]
        return which_list_first(ranked, answers(budget_usd=budget, income_source="student", **overrides))

    def test_the_budget_leads_up_to_twenty_points(self):
        first, line = self.order(("Malta", 83.8, 1724), ("Sierra Leone", 63.8, 650))
        self.assertTrue(first)
        self.assertEqual(line, "This list comes first: it starts with 63.8 points against 83.8 for the first ranked "
                               "country.")

    def test_the_ranking_leads_beyond_and_the_line_says_what_money_changes_it(self):
        first, line = self.order(("Australia", 83.8, 2359), ("Malta", 76.1, 1724), ("Oman", 70, None),
                                 ("Sierra Leone", 63.7, 650))
        self.assertFalse(first)
        self.assertEqual(line, "The ranking comes first. The first country within 700 USD is number 4 of 4, with "
                               "63.7 points against 83.8. The lowest living cost among the first 4 is 650 USD "
                               "(Sierra Leone).")

    def test_the_lowest_cost_is_that_of_the_first_ten(self):
        rows = [(f"Land {i}", 80 - i, 2000 - i) for i in range(10)] + [("Last", 50, 600)]
        self.assertIn("The lowest living cost among the first ten is 1,991 USD (Land 9).", self.order(*rows)[1])

    def test_the_ranking_leads_when_its_first_country_is_within_the_budget(self):
        first, line = self.order(("Benin", 80, 650), ("Malta", 79, 1724))
        self.assertFalse(first)
        self.assertEqual(line, "The ranking comes first: its first country is within the budget.")

    def test_the_ranking_leads_for_a_job_there_and_when_nothing_is_within(self):
        rows = (("Malta", 80, 1724), ("Benin", 79, 650))
        first, line = which_list_first([Row("MT", *rows[0][:2], {}, cost=1724), Row("BJ", *rows[1][:2], {}, cost=650)],
                                       answers(budget_usd=700, income_source="job_seeker"))
        self.assertFalse(first)
        self.assertEqual(line, "The ranking comes first: pay from a job there decides the budget.")
        self.assertEqual(self.order(("Malta", 80, 1724)), (False, "The ranking comes first."))

    def test_ranking_md_and_json_carry_the_line(self):
        a, _w, ctx = build(budget_usd=1600, auto_exclusions_kept=["CC"], blacklist=[])
        a["importance"].update(cost="very", economy="nice")
        result = rank(a, propose_weights(a)[0], ctx)
        with tempfile.TemporaryDirectory() as d:
            write_outputs(result, pathlib.Path(d), ctx)
            md = (pathlib.Path(d) / "ranking.md").read_text(encoding="utf-8")
            saved = json.loads((pathlib.Path(d) / "ranking.json").read_text(encoding="utf-8"))
        self.assertIn(f"## Within your budget\n\n{saved['budget_line']}\n", md)
        self.assertIn("comes first", saved["budget_line"])
        self.assertIn(saved["budget_first"], (True, False))


class WayInTest(unittest.TestCase):
    def ways(self, **overrides):
        a, w, ctx = build(auto_exclusions_kept=["CC"], blacklist=[], **overrides)
        a["importance"].update(cost="nice", economy="nice")
        result = rank(a, w, ctx)
        return {r.code: r.ways for r in result.ranked}, result, ctx

    def test_names_the_routes_that_passed_for_this_person(self):
        ways, _result, _ctx = self.ways(monthly_income_usd=3000)
        self.assertEqual(ways["BB"], ["remote worker (3,000 USD a month)"])
        ways, _result, _ctx = self.ways(income_source="retired_passive", monthly_income_usd=3000,
                                        savings_usd=300000, age_band="60_plus")
        self.assertEqual(ways["BB"], ["investor (250,000 USD)", "retirement (1,000 USD a month)"])

    def test_each_kind_of_amount_and_the_smallest_of_a_type(self):
        def way(routes, **overrides):
            return knockouts.ways_in("BB", {"facts": {"residence_routes": {"value": routes}}},
                                     answers(**overrides))
        student = dict(income_source="student", savings_usd=99999)
        self.assertEqual(way([{"type": "study", "min_funds_usd": 12725}], **student),
                         ["study (12,725 USD in savings)"])
        self.assertEqual(way([{"type": "investor"}]), ["investor (amount unknown)"])
        self.assertEqual(way([{"type": "investor", "min_investment_usd": 90000},
                              {"type": "investor", "min_investment_usd": 85520},
                              {"type": "investor"}], savings_usd=100000), ["investor (85,520 USD)"])
        self.assertEqual(way([{"type": "work_permit"}], need_local_job="yes"), ["work permit"])

    def test_a_way_in_that_ends_says_after_how_many_months(self):
        def way(*routes):
            return knockouts.ways_in("BB", {"facts": {"residence_routes": {"value": list(routes)}}},
                                     answers(savings_usd=20000, stay="up_to_3y"))
        nomad = {"type": "digital_nomad", "min_income_usd_month": 2000}
        self.assertEqual(way(dict(nomad, max_months=6)), ["remote worker (2,000 USD a month, up to 6 months)"])
        self.assertEqual(way({"type": "digital_nomad", "max_months": 12}),
                         ["remote worker (amount unknown, up to 12 months)"])
        savings = {"type": "digital_nomad", "min_funds_usd": 18000, "max_months": 24}
        # The end belongs to the amount that is shown, not to a longer stay that asks for more.
        self.assertEqual(way(dict(nomad, max_months=12), savings),
                         ["remote worker (2,000 USD a month, up to 12 months)"])
        self.assertEqual(way(dict(nomad, max_months=12), {"type": "digital_nomad", "min_funds_usd": 18000}),
                         ["remote worker (2,000 USD a month, up to 12 months)"])
        self.assertEqual(way(dict(nomad, max_months=12), dict(nomad, max_months=18)),
                         ["remote worker (2,000 USD a month, up to 18 months)"])
        self.assertEqual(way(dict(nomad, max_months=12), nomad), ["remote worker (2,000 USD a month)"])
        self.assertEqual(knockouts.ways_in(
            "BB", {"facts": {"residence_routes": {"value": [{"type": "work_permit", "max_months": 36}]}}},
            answers(need_local_job="yes")), ["work permit (up to 36 months)"])

    def test_a_passport_and_a_spouse_passport_are_ways_in(self):
        ways, _result, _ctx = self.ways(nationalities=["BB"])
        self.assertEqual(ways["BB"], ["your passport"])
        ways, _result, _ctx = self.ways(family="married", spouse_nationalities=["BB"])
        self.assertEqual(ways["BB"], ["spouse's passport"])

    def test_ranking_md_and_json_carry_it(self):
        _ways, result, ctx = self.ways()
        with tempfile.TemporaryDirectory() as d:
            write_outputs(result, pathlib.Path(d), ctx)
            md = (pathlib.Path(d) / "ranking.md").read_text(encoding="utf-8")
            saved = json.loads((pathlib.Path(d) / "ranking.json").read_text(encoding="utf-8"))
        self.assertIn("| Way in | Flags |", md)
        self.assertIn("| remote worker (3,000 USD a month) |", md)
        self.assertIn("| Country | Total | Living cost a month (USD) |", md)
        self.assertRegex(md, r"\| Betaland \| [\d.]+ \| 1,500 \|")
        self.assertEqual({r["code"]: r["ways"] for r in saved["ranked"]}["BB"],
                         ["remote worker (3,000 USD a month)"])


class FamilyPointFlagTest(unittest.TestCase):
    def flags(self, facts, points, level="very", **overrides):
        a, _w, ctx = build(auto_exclusions_kept=["CC"], blacklist=[], **overrides)
        a["preferences"]["family_citizenship"] = points
        a["importance"].update(cost="nice", economy="nice", citizenship=level)
        weights, _ = propose_weights(a)
        for key, value in facts.items():
            ctx.countries["BB"]["facts"][key] = {"value": value, "date": "2026-02", "source": "t", "tier": "A"}
        return [f for f in by_code(rank(a, weights, ctx), "BB").flags if f.startswith("family-citizenship:")]

    FACTS = {"citizenship_by_birth": "no", "children_follow": "later",
             "spouse_follows": {"wife": "with_you", "husband": "no"}}

    def test_each_point_that_is_later_or_no_is_flagged(self):
        self.assertEqual(self.flags(self.FACTS, ["birth", "children", "wife", "husband"]),
                         ["family-citizenship:birth:no", "family-citizenship:children:later",
                          "family-citizenship:husband:no"])

    def test_flagged_also_when_citizenship_is_not_counted(self):
        self.assertEqual(self.flags(self.FACTS, ["children"], "none"), ["family-citizenship:children:later"])

    def test_not_for_a_passport_they_hold_or_a_value_not_on_file(self):
        self.assertEqual(self.flags(self.FACTS, ["children"], nationalities=["BB"]), [])
        self.assertEqual(self.flags({"children_follow": None}, ["children"]), [])


class UnknownStudyMoneyTest(unittest.TestCase):
    def flags(self, *amounts, savings=6000, **overrides):
        a, w, ctx = build(auto_exclusions_kept=["CC"], blacklist=[], income_source="student",
                          savings_usd=savings, **overrides)
        a["importance"].update(cost="nice", economy="nice")
        routes = [{"type": "study", "min_funds_usd": n, "leads_to_pr": True} for n in amounts]
        ctx.countries["BB"]["facts"]["residence_routes"]["value"] = routes
        return [f for f in by_code(rank(a, w, ctx), "BB").flags if f.endswith("study") or ":study:" in f]

    def test_no_amount_on_file_is_flagged(self):
        self.assertEqual(self.flags(None), ["unknown-minimum:study"])
        self.assertEqual(self.flags(None, 10000), ["unknown-minimum:study"])

    def test_a_known_amount_says_what_it_said_before(self):
        self.assertEqual(self.flags(10000), ["route-funds:study:10000"])
        self.assertEqual(self.flags(5000), [])
        self.assertEqual(self.flags(None, 5000), [])


class RouteFirstNoteTest(unittest.TestCase):
    def test_said_under_the_filter_table_when_the_route_check_removed_countries(self):
        a, w, ctx = build(income_source="retired_passive", monthly_income_usd=0)
        result = rank(a, w, ctx)
        self.assertTrue(result.knockout_counts["route_gate"])
        with tempfile.TemporaryDirectory() as d:
            write_outputs(result, pathlib.Path(d), ctx)
            md = (pathlib.Path(d) / "ranking.md").read_text(encoding="utf-8")
        self.assertIn('The route check comes first, so countries counted under route_gate may also fail a "must have".',
                      md)



class NoPermanentResidenceTest(unittest.TestCase):
    """The score follows the person's own way in: BB has a remote worker route that leads to no residence."""

    def result(self, leads=False, levels=None, **overrides):
        a, _w, ctx = build(auto_exclusions_kept=["CC"], blacklist=[], **overrides)
        a["importance"].update(cost="nice", economy="nice", residence="very", citizenship="very")
        a["importance"].update(levels or {})
        ctx.countries["BB"]["facts"]["residence_routes"]["value"] = [
            {"type": "digital_nomad", "min_income_usd_month": 3000, "leads_to_pr": leads}]
        weights, _ = propose_weights(a)
        return rank(a, weights, ctx)

    def scores(self, **kw):
        row = by_code(self.result(**kw), "BB")
        return row.scores["residence"], row.scores["citizenship"]

    def test_residence_is_at_most_2_and_citizenship_half(self):
        residence, citizenship = self.scores(leads=True)
        self.assertGreater(residence, 2)
        self.assertEqual(self.scores(), (2.0, round(citizenship / 2, 2)))

    def test_flagged_when_only_citizenship_is_counted(self):
        row = by_code(self.result(levels={"residence": "none"}), "BB")
        self.assertIn("route-no-pr", row.flags)

    def test_a_residence_must_removes_it(self):
        result = self.result(levels={"residence": "must"})
        removed = {r.code: r.reason for r in result.removed}
        self.assertEqual(removed["BB"], "residence: no route that fits you leads to permanent residence")
        self.assertEqual(result.knockout_counts["residence"], 1 + ("CC" in removed))

    def test_a_kept_country_comes_back(self):
        result = self.result(levels={"residence": "must"}, kept_countries=["BB"])
        self.assertEqual(by_code(result, "BB").scores["residence"], 2.0)

    def test_unchanged_for_other_ways_in(self):
        full = self.scores(leads=True)
        self.assertEqual(self.scores(family="married", spouse_nationalities=["BB"]), full)
        self.assertEqual(self.scores(stay="short_visits"), full)
        self.assertEqual(self.scores(nationalities=["BB"]), (10, 10))


class MissingWithoutAChoiceTest(unittest.TestCase):
    def row(self, **preferences):
        a, _w, ctx = build(auto_exclusions_kept=["CC"], blacklist=[])
        a["importance"].update(cost="nice", economy="nice")
        a["preferences"].update(preferences)
        weights, _ = propose_weights(a)
        for code in ("BB",):
            for key in ("culture_regions", "climate"):
                ctx.countries[code]["facts"].pop(key, None)
        return by_code(rank(a, weights, ctx), "BB")

    def test_nothing_picked_is_scored_5_and_not_called_missing(self):
        row = self.row()
        self.assertEqual((row.scores["culture"], row.scores["climate"]), (5.0, 5.0))
        self.assertNotIn("missing:culture", row.flags)
        self.assertNotIn("missing:climate", row.flags)

    def test_missing_data_is_still_said(self):
        flags = self.row(cultures=["western"], climate=["mild"]).flags
        self.assertIn("missing:culture", flags)
        self.assertIn("missing:climate", flags)


class NoBudgetTest(unittest.TestCase):
    def test_ranks_without_a_budget_when_cost_is_not_counted(self):
        a, _w, ctx = build(auto_exclusions_kept=["CC"], blacklist=[])
        del a["budget_usd"]
        a["importance"].update(cost="none", economy="nice")
        weights, _ = propose_weights(a)
        result = rank(a, weights, ctx)
        self.assertTrue(result.ranked)
        self.assertIsNone(result.within_budget)
        self.assertEqual(by_code(result, "BB").cost, 1500)



class NothingWithinBudgetTest(unittest.TestCase):
    def test_names_the_three_lowest_with_rank_and_amount(self):
        a, _w, ctx = build(budget_usd=100, auto_exclusions_kept=["CC"], blacklist=[])
        a["importance"].update(cost="very", economy="nice")
        weights, _ = propose_weights(a)
        result = rank(a, weights, ctx)
        self.assertEqual(result.within_budget, [])
        lowest = sorted((r for r in result.ranked if r.cost is not None), key=lambda r: r.cost)[:3]
        ranks = {r.code: i for i, r in enumerate(result.ranked, 1)}
        with tempfile.TemporaryDirectory() as d:
            write_outputs(result, pathlib.Path(d), ctx)
            md = (pathlib.Path(d) / "ranking.md").read_text(encoding="utf-8")
        section = md.split("## Within your budget", 1)[1].split("## Ranking", 1)[0]
        self.assertIn("The lowest living costs on file among the ranked countries:", section)
        rows = [line for line in section.splitlines() if line.startswith("| ") and line[2].isdigit()]
        self.assertEqual(rows, [f"| {ranks[r.code]} | {r.name} | {r.total:g} | {r.cost:,} |" for r in lowest])


if __name__ == "__main__":
    unittest.main()
