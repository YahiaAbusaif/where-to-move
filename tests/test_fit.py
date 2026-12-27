"""Whether the way a person wants to live fits what they can spend."""
import json
import pathlib
import tempfile
import unittest

from tests.scoring_helpers import answers, context, country
from wtm.compare import comparison_md
from wtm.explain import explain_md
from wtm.fit import fit, three
from wtm.knockouts import must_fail
from wtm.rank import Row, _ranking_md, rank, write_outputs

C = country(cost_single_usd=1000, housing_level=10,
            price_levels={"food": 80, "eating_out": 40, "transport": 50})
NAMES = {"MY": ("Malaysia", 1000), "GE": ("Georgia", 650), "AL": ("Albania", 600), "PT": ("Portugal", 1100),
         "DE": ("Germany", 1200), "CU": ("Cuba", None)}
CAR = {"housing": "own_flat", "transport": "car"}


def rows(names=NAMES):
    return [Row(code, name, 50.0, {"cost": 5}, cost=cost) for code, (name, cost) in names.items()]


class FitTest(unittest.TestCase):
    def setUp(self):
        self.ctx = context()
        self.ctx.countries = {code: dict(C, name=name) for code, (name, _cost) in NAMES.items()}

    def fit(self, budget=700, names=NAMES, style=CAR, **kw):
        return fit(rows(names), answers(budget_usd=budget, lifestyle=style, **kw), self.ctx)

    def test_the_middle_and_what_fits(self):
        got = self.fit()
        self.assertEqual((got["middle"], got["country"], got["shown"], got["budget"]), (1000, "Malaysia", 5, 700))
        self.assertEqual(got["within"], ["Georgia", "Albania"])

    def test_states_and_the_edge(self):
        for budget, state in ((999, "over"), (1000, "tight"), (1111, "tight"), (1000 / 0.9, "fits"), (3000, "fits"),
                              (None, None)):
            self.assertEqual(self.fit(budget)["state"], state, budget)

    def test_only_the_first_ten_count(self):
        many = {f"X{i}": (f"Land {i}", 500 + i) for i in range(14)}
        self.ctx.countries.update({code: dict(C, name=name) for code, (name, _c) in many.items()})
        got = self.fit(names=many)
        self.assertEqual((got["shown"], got["middle"]), (10, 504))

    def test_nothing_to_say(self):
        self.assertIsNone(self.fit(style=None))
        self.assertIsNone(self.fit(names={}))
        self.assertIsNone(self.fit(names={"CU": ("Cuba", None)}))

    def test_savings_one_step_down_largest_first(self):
        self.assertEqual(self.fit(style=dict(CAR, flex="keep"))["savings"], [])
        self.assertEqual(self.fit()["savings"], [])
        self.assertEqual(self.fit(style=dict(CAR, flex="some", flex_on=["housing", "transport"]))["savings"],
                         [("transport", "taxi", 271), ("housing", "own_room", 98)])
        every = self.fit(style=dict(CAR, flex="save", food="eat_out"))["savings"]
        self.assertEqual([part for part, _value, _usd in every], ["transport", "area", "housing", "food"])
        self.assertEqual(self.fit(style=dict(CAR, flex="some"))["savings"],
                         self.fit(style=dict(CAR, flex="save"))["savings"])

    def test_no_step_below_the_lowest_or_one_the_household_may_not_take(self):
        low = {"housing": "shared_room", "area": "cheapest", "food": "cook", "transport": "public", "flex": "save"}
        self.assertEqual(self.fit(style=low)["savings"], [])
        room = {"housing": "own_room", "flex": "some", "flex_on": ["housing"]}
        self.assertEqual(self.fit(style=room)["savings"][0][1], "shared_room")
        self.assertEqual(self.fit(style=room, family="married")["savings"], [])
        flat = dict(room, housing="own_flat")
        self.assertEqual(self.fit(style=flat, family="married")["savings"][0][1], "own_room")
        self.assertEqual(self.fit(style=flat, family="married_children")["savings"], [])

    def test_savings_compare_model_with_model(self):
        style = dict(CAR, flex="some", flex_on=["housing"])
        self.ctx.live_costs = {"MY": {"usd_month": 5000, "for": dict(
            housing="own_flat", area="ordinary", food="mixed", transport="car", adults=1, children=0)}}
        self.assertEqual(self.fit(style=style)["savings"], [("housing", "own_room", 98)])

    def test_saver_and_comfortable(self):
        self.assertEqual(three(C, answers(lifestyle={"housing": "own_room"})), (793, 902, 1585))
        pair = three(C, answers(family="married"))
        self.assertEqual(pair[1], 1500)
        self.assertGreater(pair[0], 1.5 * 793)  # a couple needs its own room
        self.assertIsNone(three(country(), answers()))


class TextTest(unittest.TestCase):
    ASSUMES = ("Living cost assumes: own flat, ordinary area, cooking and eating out about equally, own car, in a "
               "mid-sized city. A model from price levels (rent, food and transport from 2021, moved to the cost year), "
               "not a survey.")

    def setUp(self):
        self.ctx = context()
        self.ctx.countries = {"AA": dict(C, name="Homeland"),
                              **{code: dict(C, name=name) for code, (name, _cost) in NAMES.items()}}
        self.answers = answers(nationalities=list(NAMES), budget_usd=700, importance={"cost": "nice"},
                               lifestyle=dict(CAR, flex="some", flex_on=["housing", "transport"]))
        self.result = rank(self.answers, {"cost": 100}, self.ctx)

    def text(self, **kw):
        self.result.ranked = rows()
        return _ranking_md(self.result, self.ctx, dict(self.answers, **kw))

    def test_over(self):
        text = self.text()
        self.assertIn(self.ASSUMES, text)
        self.assertIn("""## Your lifestyle and your budget

The way you want to live costs about 1,000 USD a month in the middle one, by cost, of the first 6 (5 of them have a cost on file). Your budget is 700 USD. It fits in 2 of them: Georgia, Albania.
That is 300 USD a month over the budget.
One step down in Malaysia saves about: transport (taxis and ride apps) 271, housing (a room of your own in a shared flat) 98.
""", text)
        self.assertLess(text.index("## Your lifestyle"), text.index("## Filters that removed"))

    def test_fits_and_tight(self):
        text = self.text(budget_usd=1300)
        self.assertIn("It fits in all of them.\nThat leaves 300 USD a month.\n", text)
        self.assertNotIn("One step down", text)
        self.assertIn("That leaves 50 USD a month, less than a tenth of the budget.\nOne step down",
                      self.text(budget_usd=1050))
        self.assertIn("That leaves nothing, the budget is used up.", self.text(budget_usd=1000))
        self.assertIn("It fits in none of them.", self.text(budget_usd=500))

    def test_no_budget(self):
        text = self.text(budget_usd=None, importance={"cost": "none"})
        self.assertIn("(5 of them have a cost on file).\n\n", text)
        self.assertNotIn("Your budget is", text)

    def test_without_a_lifestyle_only_the_assumption_is_said(self):
        text = self.text(lifestyle=None)
        self.assertIn("Living cost assumes: own flat, ordinary area, cooking and eating out about equally, public "
                      "transport, in a mid-sized city. A model from price levels, not a survey.", text)
        self.assertNotIn("## Your lifestyle", text)
        self.assertIn("- Living cost assumes: own flat", comparison_md(["MY"], answers(), self.ctx))

    def test_one_cost_never_fits_and_exceeds_the_budget(self):
        for usd, fits in ((700.49, True), (700.51, False)):
            self.ctx.live_costs = {"MY": {"usd_month": usd, "for": dict(
            housing="own_flat", area="ordinary", food="mixed", transport="car", adults=1, children=0)}}
            row = next(r for r in rank(self.answers, {"cost": 100}, self.ctx).ranked if r.code == "MY")
            self.assertEqual((row.cost <= 700, "over-budget" in row.flags), (fits, not fits), usd)
            self.assertEqual(must_fail("cost", "MY", self.ctx.countries["MY"], self.answers, self.ctx) is None, fits)

    def test_savings_next_to_a_live_cost_say_that_they_are_the_model(self):
        note = "These savings compare two model amounts, the cost there was read live."
        self.assertNotIn(note, self.text() + explain_md(["MY"], self.answers, {"cost": 100}, self.ctx))
        self.ctx.live_costs = {"MY": {"usd_month": 1000, "for": dict(
            housing="own_flat", area="ordinary", food="mixed", transport="car", adults=1, children=0)}}
        self.assertIn(note, self.text())
        self.assertIn(note, explain_md(["MY"], self.answers, {"cost": 100}, self.ctx))

    def test_too_late_needs_a_fixed_date(self):
        for given in (dict(move_by=None), dict(move_by="2027-03", date_fixed=False), {}):
            got = rank(dict(self.answers, too_late=["GE"], **given), {"cost": 100}, self.ctx)
            self.assertFalse([r for r in got.ranked if "too-late" in r.flags], given)

    def test_the_time_they_have(self):
        check = " How long each permit takes is checked in the route screen, it does not change this ranking."
        for given, line in ((dict(move_by="2027-06", date_fixed=True), "Time: by June 2027, the date is fixed." + check),
                            (dict(move_by="2027-06-05", date_fixed=False),
                             "Time: by 5 June 2027, you would wait for a better option." + check),
                            (dict(move_by="2027-06"), "Time: by June 2027." + check),
                            (dict(move_by=None), "Time: open."),
                            (dict(move_by="2026-11"), "Time: November 2026 is already past. Which date holds now?"),
                            (dict(move_by="2026-12-20"), "Time: 20 December 2026 is already past. Which date holds now?")):
            self.assertIn("\n" + line + "\n", self.text(**given), given)
        self.assertIn("Time: by December 2026.", self.text(move_by="2026-12"))
        self.assertNotIn("Time:", self.text())

    def test_a_country_that_is_too_late_stays_with_a_flag(self):
        a = dict(self.answers, move_by="2027-03", date_fixed=True, too_late=["GE", "DE", "AD"])
        got = rank(a, {"cost": 100}, self.ctx)
        self.assertEqual({r.code for r in got.ranked if "too-late" in r.flags}, {"DE", "GE"})
        self.assertEqual([(r.code, r.total) for r in got.ranked], [(r.code, r.total) for r in self.result.ranked])
        text = _ranking_md(got, self.ctx, a)
        self.assertRegex(text, "Too late for your date, by the route screen: (Georgia, Germany|Germany, Georgia)\\. "
                               "They stay in the table and are not offered for a deep dive or as the pick\\.")
        self.assertNotIn("Too late", self.text())

    def test_a_live_cost_is_named(self):
        self.ctx.live_costs = {"MY": {"usd_month": 900, "for": dict(
            housing="own_flat", area="ordinary", food="mixed", transport="car", adults=1, children=0)}}
        self.assertIn("not a survey. Read live instead: Malaysia.", self.text())

    def test_ranking_json_has_the_key_only_with_a_lifestyle(self):
        for style, there in ((CAR, True), (None, False)):
            with tempfile.TemporaryDirectory() as tmp:
                a = dict(self.answers, lifestyle=style)
                write_outputs(rank(a, {"cost": 100}, self.ctx), pathlib.Path(tmp), self.ctx, a)
                got = json.loads((pathlib.Path(tmp) / "ranking.json").read_text(encoding="utf-8"))
                self.assertEqual("lifestyle" in got, there)

    def test_explain_says_what_each_step_down_saves_there(self):
        for flex in ("keep", "save"):
            a = dict(self.answers, lifestyle=dict(CAR, flex=flex))
            self.assertIn("One step down there saves about: transport (taxis and ride apps) 271, "
                          "area (an area with the lowest rents) ",
                          explain_md(["MY"], a, {"cost": 100}, self.ctx), flex)
        for style in (None, {"housing": "shared_room", "area": "cheapest", "food": "cook", "transport": "public"}):
            self.assertNotIn("One step down", explain_md(["MY"], dict(self.answers, lifestyle=style), {"cost": 100},
                                                         self.ctx))

    def test_explain_gives_the_three_amounts(self):
        a = dict(self.answers, lifestyle={"housing": "own_room"})
        self.assertIn("Living there a month: saver 793, your way 902, comfortable 1,585 (model).",
                      explain_md(["MY"], a, {"cost": 100}, self.ctx))
        self.assertIn("Living there a month: saver 793, an ordinary way 1,000, comfortable 1,585 (model).",
                      explain_md(["MY"], dict(a, lifestyle=None), {"cost": 100}, self.ctx))


if __name__ == "__main__":
    unittest.main()
