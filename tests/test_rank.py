import copy
import pathlib
import tempfile
import unittest

from tests.scoring_helpers import answers, context, free_movement
from wtm.constants import CATEGORY_KEYS
from wtm.rank import facts_used, rank, write_outputs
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

    def test_route_no_pr_needs_residence_weight(self):
        a, w, ctx = build(current_country="DD", blacklist=[])
        self.assertIn("route-no-pr", by_code(rank(a, w, ctx), "AA").flags)
        self.assertNotIn("route-no-pr", by_code(rank(a, w, ctx), "BB").flags)
        self.assertNotIn("route-no-pr", by_code(rank(a, w, ctx), "CC").flags)
        a["importance"]["residence"] = "none"
        w, _ = propose_weights(a)
        self.assertNotIn("route-no-pr", by_code(rank(a, w, ctx), "AA").flags)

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
            self.assertIn('No country passed all your "must have" filters.', text)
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


if __name__ == "__main__":
    unittest.main()
