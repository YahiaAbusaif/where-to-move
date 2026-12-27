import itertools
import unittest

from tests.scoring_helpers import answers, context, country
from wtm.compare import comparison_md
from wtm.home import home_flags
from wtm.knockouts import must_fail, must_unknown
from wtm.lifestyle import (
    AREA,
    FOOD,
    HOUSING,
    REFERENCE,
    TRANSPORT,
    US_REFERENCE_USD,
    basket,
    complete,
    single_cost,
)
from wtm.rank import _ranking_md, rank
from wtm.rarity import rarity
from wtm.scoring import household_cost, score_category

US = dict(general=1, housing=1, food=1, eating_out=1, transport=1)
LEVELS = dict(general=.4, housing=.1, food=.8, eating_out=.4, transport=.5)


class TestBasket(unittest.TestCase):
    def test_reference_is_the_us_number(self):
        self.assertEqual(basket(REFERENCE, US), US_REFERENCE_USD)

    def test_missing_parts_count_as_the_reference(self):
        self.assertEqual(complete({"housing": "own_room"}), dict(REFERENCE, housing="own_room"))
        self.assertEqual(complete(None), REFERENCE)

    def test_the_answers_on_flexibility_are_no_part(self):
        self.assertEqual(complete({"flex": "some", "flex_on": ["area"]}), REFERENCE)

    def test_each_area_rents_on_its_own_market(self):
        self.assertAlmostEqual(basket(REFERENCE, LEVELS), 923)
        self.assertAlmostEqual(basket(dict(housing="shared_room", area="cheapest", food="cook",
                                           transport="public"), LEVELS), 731.8)
        self.assertAlmostEqual(basket(dict(housing="own_flat", area="modern", food="eat_out",
                                           transport="taxi"), LEVELS), 1462.8)

    def test_no_step_up_costs_less(self):
        """The values of each part stand from the lowest to the highest."""
        parts = {"housing": tuple(HOUSING), "area": tuple(AREA), "food": tuple(FOOD), "transport": tuple(TRANSPORT)}
        styles = [dict(zip(parts, values)) for values in itertools.product(*parts.values())]
        for housing, food, eating_out in itertools.product((.1, .4, .9), (.3, .8), (.05, .4, 1.5)):
            levels = dict(general=.4, housing=housing, food=food, eating_out=eating_out, transport=.5)
            for style in styles:
                for part, values in parts.items():
                    up = values.index(style[part]) + 1
                    if up < len(values):
                        self.assertGreaterEqual(basket(dict(style, **{part: values[up]}), levels),
                                                basket(style, levels), (levels, style, part))


C = country(cost_single_usd=1000, housing_level=10,
            price_levels={"food": 80, "eating_out": 40, "transport": 50})
ROOM = {"housing": "own_room"}


class TestSingleCost(unittest.TestCase):
    def test_no_lifestyle_keeps_the_stored_number(self):
        self.assertEqual(single_cost(C, {}), 1000)
        self.assertAlmostEqual(single_cost(C, {"lifestyle": {}}), 1000)
        self.assertAlmostEqual(single_cost(C, {"lifestyle": dict(REFERENCE)}), 1000)

    def test_the_number_follows_the_lifestyle(self):
        self.assertAlmostEqual(single_cost(C, {"lifestyle": ROOM}), 902.49, 2)
        self.assertAlmostEqual(single_cost(C, {"lifestyle": {"transport": "car"}}), 1395.45, 2)

    def test_no_cost_on_file_stays_unknown(self):
        self.assertIsNone(single_cost(country(housing_level=10), {"lifestyle": ROOM}))
        self.assertIsNone(single_cost(country(), {}))

    def test_a_part_without_a_level_takes_the_general_one(self):
        only_food = country(cost_single_usd=1000, price_levels={"food": 80})
        all_same = country(cost_single_usd=1000)
        eats_out = {"lifestyle": {"food": "eat_out"}}
        self.assertGreater(single_cost(all_same, {"lifestyle": {"transport": "car"}}), 1000)
        self.assertNotEqual(single_cost(only_food, eats_out), single_cost(all_same, eats_out))


def for_answers(usd, lifestyle=None, adults=1, children=0):
    return {"usd_month": usd, "for": dict(complete(lifestyle), adults=adults, children=children),
            "city": "Test City", "read": "2026-12"}


class TestOneCost(unittest.TestCase):
    """The score, the filters, the ranking, rarity, the comparison and the flags about home read one number."""

    def setUp(self):
        self.ctx = context()
        self.ctx.countries = {"AA": dict(C, name="Homeland"), "BB": dict(C, name="Thereland"),
                              "CC": dict(country(housing_level=10), name="Costless")}
        self.answers = answers(nationalities=["BB", "CC"], budget_usd=1000, lifestyle=dict(ROOM),
                               importance={"cost": "nice"})

    def ranked(self, **kw):
        result = rank(dict(self.answers, **kw.pop("answers", {})), {"cost": 100}, self.ctx, **kw)
        return {r.code: r for r in result.ranked}, result

    def test_the_lifestyle_is_what_is_ranked(self):
        rows, _result = self.ranked()
        self.assertEqual(rows["BB"].cost, 902)
        self.assertEqual(rows["BB"].scores["cost"], 5)
        self.assertNotIn("general-prices", rows["BB"].flags)

    def test_general_prices_is_said_only_with_a_lifestyle(self):
        self.ctx.countries["BB"] = dict(country(cost_single_usd=1000, housing_level=10), name="Thereland")
        self.assertIn("general-prices", self.ranked()[0]["BB"].flags)
        self.assertNotIn("general-prices", self.ranked(answers={"lifestyle": None})[0]["BB"].flags)
        self.assertNotIn("general-prices", self.ranked()[0]["CC"].flags)

    def test_a_live_cost_replaces_the_model(self):
        self.ctx.live_costs = {"BB": for_answers(1400, ROOM)}
        rows, result = self.ranked()
        self.assertEqual((rows["BB"].cost, rows["BB"].scores["cost"]), (1400, 0))
        self.assertIn("over-budget", rows["BB"].flags)
        self.assertIn("| Thereland | 0 | 1,400 |", _ranking_md(result, self.ctx))
        self.assertEqual(rarity(self.answers, self.ctx)["budget"]["count"], 2)
        self.assertIn("| Living cost for the household a month (USD) | 1,400 | 902 |",
                      comparison_md(["BB"], self.answers, self.ctx))

    def test_a_live_cost_says_nothing_about_general_prices(self):
        self.ctx.countries["BB"] = dict(country(cost_single_usd=1000), name="Thereland")
        self.ctx.live_costs = {"BB": for_answers(900, ROOM)}
        self.assertNotIn("general-prices", self.ranked()[0]["BB"].flags)

    def test_a_live_cost_for_another_lifestyle_is_ignored(self):
        for other in (for_answers(1400), for_answers(1400, dict(ROOM, food="cook")), for_answers(1400, ROOM, adults=2)):
            self.ctx.live_costs = {"BB": other}
            self.assertEqual(self.ranked()[0]["BB"].cost, 902)

    def test_a_live_cost_counts_where_the_data_has_none(self):
        cc = self.ctx.countries["CC"]
        self.assertIsNone(household_cost("CC", cc, self.answers, self.ctx))
        self.assertTrue(must_unknown("cost", "CC", cc, self.answers, self.ctx))
        self.assertEqual(rarity(self.answers, self.ctx)["budget"]["unknown"], 1)
        self.ctx.live_costs = {"CC": for_answers(1200, ROOM)}
        self.assertEqual(score_category("cost", "CC", cc, self.answers, self.ctx), 1)
        self.assertIn("1,200", must_fail("cost", "CC", cc, self.answers, self.ctx))
        self.assertFalse(must_unknown("cost", "CC", cc, self.answers, self.ctx))
        self.assertEqual(rarity(self.answers, self.ctx)["budget"], {"usd": 1000, "count": 2, "unknown": 0})
        must = dict(self.answers, importance={"cost": "must"}, budget_usd=500)
        self.assertEqual({n["code"]: n["above"] for n in rarity(must, self.ctx)["nearest"]}, {"BB": 402, "CC": 700})

    def test_a_verified_cost_score_does_not_hide_the_lifestyle(self):
        verified = {"BB": {"cost": 9, "safety": 3}}
        self.assertEqual(self.ranked(verified=verified)[0]["BB"].scores["cost"], 5)
        self.assertEqual(self.ranked(verified=verified, answers={"lifestyle": None})[0]["BB"].scores["cost"], 9)
        self.assertEqual(verified, {"BB": {"cost": 9, "safety": 3}})

    def test_a_couple_in_antigua_still_reads_3044(self):
        self.ctx.countries["BB"] = dict(country(cost_single_usd=2029), name="Thereland")
        pair = {"lifestyle": None, "family": "married", "budget_usd": 3043.5}
        self.assertEqual(self.ranked(answers=pair)[0]["BB"].cost, 3044)
        self.assertNotIn("over-budget", self.ranked(answers=pair)[0]["BB"].flags)

    def test_leaving_for_a_lower_cost_compares_the_same_lifestyle(self):
        """Eating out costs more there, though the stored numbers say the opposite."""
        self.ctx.countries["AA"] = country(cost_single_usd=1000, price_levels={"eating_out": 5, "food": 5})
        there = country(cost_single_usd=990, price_levels={"eating_out": 90, "food": 40})
        a = dict(self.answers, why_move=["cost"], lifestyle=None)
        self.assertNotIn("no-gain:cost", home_flags("BB", there, {}, a, self.ctx))
        a["lifestyle"] = {"food": "eat_out"}
        self.assertIn("no-gain:cost", home_flags("BB", there, {}, a, self.ctx))

    def test_a_home_without_a_cost_crashes_nothing(self):
        self.ctx.countries["AA"] = dict(country(), name="Homeland")
        rows, _result = self.ranked(answers={"why_move": ["cost"]})
        self.assertNotIn("no-gain:cost", rows["BB"].flags)
        self.assertIn("| 902 | no data | no data |", comparison_md(["BB"], self.answers, self.ctx))


if __name__ == "__main__":
    unittest.main()
