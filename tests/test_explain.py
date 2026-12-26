"""Why a country is where it is, or why it is out."""
import unittest

from tests import helpers
from tests.scoring_helpers import answers, context, country
from wtm import data
from wtm.explain import explain_md
from wtm.knockouts import _route_result, route_misses
from wtm.rank import rank

W = {"cost": 60, "safety": 40}


class ExplainTest(unittest.TestCase):
    def text(self, code, weights=W, ctx=None, **kw):
        a = answers(**dict({"nationalities": ["BB"], "current_country": "DD"}, **kw))
        return explain_md([code], a, weights, ctx or context())

    def test_a_ranked_country_shows_where_the_points_went(self):
        text = self.text("AA")
        ctx = context()
        row = next(r for r in rank(answers(nationalities=["BB"], current_country="DD"), W, ctx).ranked if r.code == "AA")
        self.assertIn(f"{row.total:g} points", text)
        self.assertIn("| cost | 60 |", text)
        self.assertIn("cost_single_usd 1,200", text)
        self.assertIn("Way in:", text)

    def test_every_reason_is_named_not_only_the_first(self):
        text = self.text("BB", nationalities=["AA"], blacklist=["BB"], budget_usd=1000, monthly_income_usd=2000,
                         importance={"cost": "must"})
        self.assertIn("on your blacklist", text)
        self.assertIn("asks for 3,000 USD a month, you have 2,000", text)
        self.assertIn("above the 1,000 budget", text)

    def test_a_removed_country_says_where_it_would_stand(self):
        text = self.text("CC")
        self.assertIn("active war", text)
        self.assertRegex(text, r"If you keep it anyway, it would be number \d of \d with [\d.]+ points")

    def test_a_removed_country_does_not_change_the_answers(self):
        a = answers(nationalities=["BB"], current_country="DD", blacklist=["CC"])
        explain_md(["CC"], a, W, context())
        self.assertEqual(a["blacklist"], ["CC"])
        self.assertNotIn("kept_countries", a)

    def test_the_country_they_live_in(self):
        text = self.text("AA", current_country="AA")
        self.assertIn("your current country", text)
        self.assertNotIn("If you keep it", text)

    def test_a_kept_country_names_what_it_misses(self):
        text = self.text("CC", kept_countries=["CC"])
        self.assertIn("You kept it", text)
        self.assertIn("active war", text)

    def test_a_country_without_facts(self):
        ctx = context()
        ctx.countries["CC"]["facts"] = {}
        self.assertIn("not enough data", self.text("CC", ctx=ctx))

    def test_the_blacklist_has_to_go_first(self):
        text = self.text("AA", blacklist=["AA"])
        self.assertIn("If you take it off your blacklist and keep it, it would be number", text)

    def test_a_deep_dive_score_is_not_shown_with_stored_figures(self):
        a = answers(nationalities=["BB"], current_country="DD")
        text = explain_md(["AA"], a, W, context(), verified={"AA": {"cost": 0}})
        self.assertIn("from your deep dive", text)
        self.assertNotIn("cost_single_usd", text)


class RouteMissTest(unittest.TestCase):
    def test_a_reason_exists_exactly_when_a_route_does_not_fit(self):
        real = data.load_countries(helpers.SKILL_DIR / "data" / "countries.json")
        people = [data.load_json(p) for p in sorted((helpers.FIXTURES / "personas").glob("*.json"))]
        people.append(answers(nationalities=["EG"], stay="over_5y", invest="no", income_source="retired_passive",
                              age_band="30_44", monthly_income_usd=100, savings_usd=0))
        seen = set()
        for a in people:
            for code, c in real.items():
                for route in c["facts"].get("residence_routes", {}).get("value") or []:
                    miss = route_misses(route, a)
                    self.assertEqual(miss is None, _route_result(route, a) != "no", (code, route["type"]))
                    seen.add((miss or "")[:12])
        self.assertGreater(len(seen), 5)

    def test_words(self):
        base = {"type": "investor", "min_income_usd_month": None, "min_funds_usd": None, "min_investment_usd": 9000}
        self.assertEqual(route_misses(base, answers(savings_usd=500)), "investor: asks for 9,000 USD, you have 500 in savings")
        self.assertEqual(route_misses(base, answers(invest="no")), "investor: you said that you would not invest")
        self.assertEqual(route_misses(dict(base, excluded_nationalities=["ZZ"]), answers()),
                         "investor: not open to your passport")


if __name__ == "__main__":
    unittest.main()
