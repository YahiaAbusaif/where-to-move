import datetime
import importlib
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

from tests import helpers
from tests.scoring_helpers import answers, context, country
from tools import common
from wtm import constants, data, knockouts, visa
from wtm.constants import CATEGORY_KEYS
from wtm.knockouts import must_fail
from wtm.rank import rank
from wtm.rarity import rarity, rarity_md
from wtm.scoring import make_context

# The package attributes `rank` and `rarity` can be shadowed, so the modules are taken by name.
rank_module = importlib.import_module("wtm.rank")
rarity_module = importlib.import_module("wtm.rarity")


FAITH_FACTS = {"worship_access": {"muslim": "many"}, "religious_restrictions": "none"}


def place(name, muslim, pr_path, homicide=None, **facts):
    facts.update(FAITH_FACTS, religion_shares={"muslim": muslim}, pr_path=pr_path)
    facts.setdefault("conflict_risk", "none")
    if homicide is not None:
        facts["homicide_rate"] = homicide
    return dict(country(**facts), name=name)


def made_up():
    ctx = context()
    ctx.countries = {
        "MA": place("Mab", 0.9, False, 1),
        "MB": place("Mib", 0.8, False, 1),
        "CH": place("Cho", 0.1, True, 1, political_stability_pct=80),
        "NO": place("Nou", 0.1, True),
        "HI": place("Hix", 0.1, False, 20),
        "NF": {"name": "No facts", "facts": {}},
    }
    return ctx


def wanting(*musts, very=(), **overrides):
    importance = {k: "nice" for k in CATEGORY_KEYS}
    importance.update({k: "must" for k in musts})
    importance.update({k: "very" for k in very})
    return answers(importance=importance, **overrides)


CONFLICT = dict(religion_env="muslim_majority")


class MadeUpTest(unittest.TestCase):
    def result(self, *musts, ctx=None, **overrides):
        return rarity(wanting(*musts, **overrides), ctx or made_up())

    def conflicting(self):
        return self.result("residence", "religion", "safety", **CONFLICT)

    def alone(self, result):
        return {row["key"]: (row["count"], row["unknown"]) for row in result["alone"]}

    def left(self, result):
        return [(row["key"], row["left"]) for row in result["together"]]

    def test_alone_and_total(self):
        result = self.conflicting()
        self.assertEqual(result["total"], 5)
        self.assertEqual(self.alone(result),
                         {"residence": (2, 0), "homicide": (4, 1), "war": (5, 0), "majority": (2, 0)})

    def test_together_adds_the_one_that_leaves_fewest(self):
        self.assertEqual(self.left(self.conflicting()),
                         [("residence", 2), ("majority", 0), ("homicide", 0), ("war", 0)])

    def test_conflict_names_the_two_and_not_the_harmless_ones(self):
        result = self.conflicting()
        self.assertEqual(result["conflict"], ["residence", "majority"])
        self.assertEqual(result["restored"], {"residence": 2, "majority": 2})

    def test_nearest_miss_one(self):
        nearest = self.conflicting()["nearest"]
        self.assertEqual([(n["code"], n["keys"]) for n in nearest],
                         [("CH", ["majority"]), ("MA", ["residence"]), ("MB", ["residence"]), ("NO", ["majority"])])

    def test_nearest_is_at_most_five(self):
        ctx = made_up()
        for code in ("M1", "M2", "M3"):
            ctx.countries[code] = place(code, 0.9, False, 1)
        self.assertEqual(len(self.result("residence", "religion", ctx=ctx, **CONFLICT)["nearest"]), 5)

    def test_nearest_names_only_countries_the_ranking_could_list(self):
        # CH and MA come first by name; one is blacklisted, the other is where the person lives.
        result = self.result("residence", "religion", "safety", blacklist=["CH"], current_country="MA", **CONFLICT)
        self.assertEqual([(n["code"], n["keys"]) for n in result["nearest"]],
                         [("MB", ["residence"]), ("NO", ["majority"])])

    def test_nearest_takes_the_fewest_among_the_listable(self):
        result = self.result("residence", "religion", blacklist=["CH", "MA", "MB", "NO"], **CONFLICT)
        self.assertEqual([(n["code"], n["keys"]) for n in result["nearest"]], [("HI", ["residence", "majority"])])
        nobody = self.result("residence", "religion", blacklist=["CH", "MA", "MB", "NO", "HI"], **CONFLICT)
        self.assertEqual(nobody["nearest"], [])
        self.assertNotIn("come closest", rarity_md(nobody))

    def two_conflicts(self):
        customs = [{"key": k, "label": k.title(), "importance": "must"} for k in ("surf", "golf")]
        mine = wanting("residence", "religion", custom_categories=customs, **CONFLICT)
        estimates = {"surf": {"MA": 8, "CH": 8, "MB": 1, "NO": 1, "HI": 1},
                     "golf": {"MB": 8, "NO": 8, "MA": 1, "CH": 1, "HI": 1}}
        return rarity(mine, made_up(), custom=estimates)

    def test_two_separate_conflicts_still_show_a_way_out(self):
        result = self.two_conflicts()
        self.assertEqual(set(result["restored"].values()), {0})
        self.assertEqual([(n["code"], n["keys"]) for n in result["nearest"]],
                         [("CH", ["majority", "custom:golf"]), ("MA", ["residence", "custom:golf"]),
                          ("MB", ["residence", "custom:surf"]), ("NO", ["majority", "custom:surf"])])
        md = rarity_md(result)
        self.assertIn("Dropping one condition is not enough", md)
        self.assertNotIn("If you drop", md)
        self.assertIn("4 countries miss 2 of your conditions:", md)
        self.assertIn("- Cho: a Muslim majority; Golf, estimate of 4 or more", md)

    def test_a_single_condition_nobody_meets_is_the_conflict(self):
        result = self.result("residence", "religion", religion_env="christian_majority")
        self.assertEqual(result["conflict"], ["majority"])
        self.assertEqual(result["restored"], {"majority": 2})

    def test_nothing_to_explain_when_some_country_meets_all(self):
        result = self.result("residence", "safety")
        self.assertEqual((result["conflict"], result["restored"], result["nearest"]), ([], {}, []))
        self.assertEqual(self.left(result)[-1][1], 2)

    def test_very_important_among_survivors(self):
        self.assertEqual(self.result("residence", very=("safety",))["very"], {"count": 1, "of": 2})
        self.assertIsNone(self.result("residence")["very"])

    def test_verified_score_counts_for_very_important(self):
        result = rarity(wanting("residence", very=("safety",)), made_up(), verified={"NO": {"safety": 8}})
        self.assertEqual(result["very"], {"count": 2, "of": 2})

    def test_livable_applies_exclusions_and_route_gate(self):
        ctx = made_up()
        ctx.countries["CH"]["facts"]["sanctions_daily_life"] = {"value": True}
        self.assertEqual(self.result("residence", ctx=ctx)["livable"], 1)
        self.assertEqual(self.result("residence", ctx=ctx, auto_exclusions_kept=["CH"])["livable"], 2)
        ctx.countries["NO"]["facts"]["residence_routes"] = {"value": []}
        self.assertEqual(self.result("residence", ctx=ctx)["livable"], 0)

    def test_livable_leaves_out_blacklist_and_current_country(self):
        self.assertEqual(self.result("residence", blacklist=["CH"])["livable"], 1)
        self.assertEqual(self.result("residence", current_country="CH")["livable"], 1)
        md = rarity_md(self.result("residence"))
        for removed in ("your current country", "your blacklist", "automatic exclusions", "residence route"):
            self.assertIn(removed, md)

    def test_a_kept_country_is_listed_although_it_misses_a_condition(self):
        result = self.result("residence", kept_countries=["MA"])
        self.assertEqual((result["together"][-1]["left"], result["livable"], result["kept"]), (2, 3, 1))
        self.assertIn("1 you kept", rarity_md(result))
        at_zero = self.result("residence", "religion", kept_countries=["HI"], **CONFLICT)
        self.assertEqual((at_zero["livable"], at_zero["kept"]), (1, 1))
        self.assertIn("1 you kept", rarity_md(at_zero))

    def test_kept_countries_are_counted_in_the_right_grammar(self):
        one = self.result("residence", kept_countries=["MA"])
        self.assertIn("It includes 1 you kept that misses a condition.", rarity_md(one))
        two = self.result("residence", kept_countries=["MA", "MB"])
        self.assertIn("It includes 2 you kept that miss a condition.", rarity_md(two))

    def test_the_drop_table_says_what_its_counts_leave_in(self):
        note = ("before the automatic exclusions, the route check, your blacklist and the rule on countries "
                "no better than home")
        self.assertIn(note, rarity_md(self.conflicting()))
        self.assertNotIn(note, rarity_md(self.result("residence")))

    def test_labels_and_limits_come_from_where_the_rules_live(self):
        self.assertIs(rarity_module.JUSTICE_LABELS, knockouts.JUSTICE_LABELS)
        for module in (rarity_module, knockouts):
            self.assertIs(module.TAX_LIMITS, constants.TAX_LIMITS)
        for module in (rarity_module, rank_module):
            self.assertIs(module.CUSTOM_PASS, constants.CUSTOM_PASS)
        for module in (rarity_module, knockouts):
            self.assertIs(module.SERVICE_PASS, constants.SERVICE_PASS)

    def test_own_passport_meets_residence(self):
        self.assertEqual(self.alone(self.result("residence", nationalities=["MA"])), {"residence": (3, 0)})

    def test_custom_must_uses_estimates(self):
        mine = wanting(custom_categories=[{"key": "surf", "label": "Surfing", "importance": "must"}])
        result = rarity(mine, made_up(), custom={"surf": {"MA": 8, "MB": 2}})
        self.assertEqual(self.alone(result), {"custom:surf": (4, 3)})

    def test_no_must_have_says_so(self):
        result = self.result()
        self.assertEqual((result["alone"], result["together"], result["conflict"]), ([], [], []))
        self.assertIn('no "must have"', rarity_md(result))

    def test_md_gives_counts_at_zero(self):
        md = rarity_md(self.conflicting())
        self.assertIn("No country meets every condition", md)
        self.assertIn("2 of 5", md)
        self.assertIn("Cho: a Muslim majority", md)
        self.assertIn("countries miss 1 of your conditions:", md)
        self.assertIn("| If you drop |", md)


class SplitTest(unittest.TestCase):
    """Each separate reason a country can be removed for is its own condition."""

    def keys(self, mine, **facts):
        ctx = context()
        ctx.countries = {"BB": country(**facts)}
        return {row["key"]: (row["count"], row["unknown"]) for row in rarity(mine, ctx)["alone"]}

    def test_citizenship(self):
        mine = wanting("citizenship", citizenship_within=5, keep_nationality=True)
        self.assertEqual(self.keys(mine, naturalization_years=None, dual_citizenship="yes"),
                         {"citizenship": (0, 0), "citizenship_within": (0, 0), "keep_nationality": (1, 0)})
        self.assertEqual(self.keys(mine, naturalization_years=10, dual_citizenship="no"),
                         {"citizenship": (1, 0), "citizenship_within": (0, 0), "keep_nationality": (0, 0)})

    def test_a_category_it_does_not_know_raises(self):
        """A new category must not be counted with the conditions of another one."""
        with self.assertRaises(KeyError):
            rarity_module._parts("no_such_category", wanting("cost"), context())

    def test_justice_parts(self):
        mine = wanting("rule_of_law", justice=["corruption", "speech"])
        self.assertEqual(self.keys(mine, cpi=20), {"corruption": (0, 0), "speech": (1, 1)})

    def test_services_and_ownership_only_as_chosen(self):
        mine = wanting("services", "ownership", "culture", "climate", "distance", "cost",
                       services=["schools"], ownership=["business"], budget_usd=0)
        self.assertEqual(set(self.keys(mine)), {"services:schools", "business"})

    def test_entry_days_and_level(self):
        mine = wanting("entry", stay="short_visits", visit_days=30)
        self.assertEqual(set(self.keys(mine)), {"entry", "entry_days"})


class AgreesWithRankTest(unittest.TestCase):
    """The survivors are the countries that fail no "must have" of the ranking."""

    def test_personas_on_real_data(self):
        ctx = real_context()
        for path in sorted((helpers.FIXTURES / "personas").glob("*.json")):
            mine = json.loads(path.read_text(encoding="utf-8"))
            mine["importance"] = {k: "must" for k in CATEGORY_KEYS}
            expected = sum(
                1 for code, c in ctx.countries.items()
                if c.get("facts") and not any(must_fail(k, code, c, mine, ctx) for k in CATEGORY_KEYS))
            with self.subTest(path.stem):
                self.assertEqual(rarity(mine, ctx)["together"][-1]["left"], expected)


class LivableTest(unittest.TestCase):
    """`livable` is the length of the list the ranking will show."""

    def test_same_as_the_ranking_on_real_data(self):
        ctx = real_context()
        weights = {k: 0 for k in CATEGORY_KEYS}
        weights["residence"] = 100
        egypt = dict(nationalities=["EG"], current_country="EG", religion="muslim", **CONFLICT)
        cases = {path.stem: json.loads(path.read_text(encoding="utf-8"))
                 for path in sorted((helpers.FIXTURES / "personas").glob("*.json"))}
        cases["no must"] = wanting(**egypt)
        cases["must"] = wanting("religion", "citizenship", citizenship_within=10, **egypt)
        listed = [r.code for r in rank(cases["must"], weights, ctx).ranked]
        cases["blacklist"] = dict(cases["must"], blacklist=listed[:2])
        cases["kept"] = dict(cases["must"], kept_countries=["CH", "US"])
        for name, mine in cases.items():
            with self.subTest(name):
                self.assertEqual(rarity(mine, ctx)["livable"], len(rank(mine, weights, ctx).ranked))
        self.assertEqual(rarity(cases["blacklist"], ctx)["livable"], len(listed) - 2)
        self.assertEqual(rarity(cases["kept"], ctx)["kept"], 2)


def real_context():
    helpers.need_visa_table()
    doc, languages = common.load_data(common.DATA_DIR)
    matrix = visa.load_visa_matrix(common.DATA_DIR / "visa-matrix.csv")
    return make_context(doc["countries"], languages, matrix, datetime.date(2026, 12, 24),
                        agreements=data.load_free_movement(common.DATA_DIR / "free-movement.json"),
                        visa_days=visa.load_visa_days(common.DATA_DIR / "visa-matrix.csv"))


class RealCountsTest(unittest.TestCase):
    """The example of the design, section 10, counted apart from the engine. Update LEFT when data changes."""

    # Countries left as each is added: Muslim majority, path to citizenship, within 10 years, corruption above 33.
    LEFT = [51, 38, 32, 14]

    def test_design_example(self):
        ctx = real_context()
        steps = (wanting("religion", religion_env="muslim_majority"),
                 wanting("religion", "citizenship", religion_env="muslim_majority"),
                 wanting("religion", "citizenship", religion_env="muslim_majority", citizenship_within=10),
                 wanting("religion", "citizenship", "rule_of_law", religion_env="muslim_majority",
                         citizenship_within=10))
        self.assertEqual([rarity(mine, ctx)["together"][-1]["left"] for mine in steps], self.LEFT)


class CliTest(unittest.TestCase):
    def test_cli_writes_and_prints_rarity(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = pathlib.Path(tmp)
            mine = wanting("religion", nationalities=["EG"], current_country="EG", religion="muslim", **CONFLICT)
            (ws / "answers.json").write_text(json.dumps(mine), encoding="utf-8")
            p = subprocess.run([sys.executable, str(helpers.SCRIPTS / "wtm.py"), "rarity", str(ws)],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            md = (ws / "rarity.md").read_text(encoding="utf-8")
        self.assertIn("Muslim majority", md)
        self.assertIn(md.strip(), p.stdout)



def priced(**costs):
    """One country per name with that living cost, and nothing else that removes it."""
    ctx = context()
    ctx.countries = {name: place(name, 0.1, True, **({} if cost is None else {"cost_single_usd": cost}))
                     for name, cost in costs.items()}
    return ctx


class ShortListTest(unittest.TestCase):
    """What rarity.md says when the ranking lists fewer than 5 countries."""

    def result(self, *musts, ctx=None, **overrides):
        return rarity(wanting(*musts, **overrides), ctx or made_up())

    def test_left_out_names_the_reason_the_ranking_gives(self):
        ctx = made_up()
        ctx.countries["MB"]["facts"]["conflict_risk"]["value"] = "active_war"
        result = self.result("religion", ctx=ctx, blacklist=["MA"], **CONFLICT)
        self.assertEqual([(r["name"], r["reason"]) for r in result["left_out"]],
                         [("Mab", "on your blacklist"), ("Mib", "automatic exclusion: active war")])
        md = rarity_md(result)
        self.assertIn("These countries meet every condition and are still left out:", md)
        self.assertIn("- Mib: automatic exclusion: active war", md)

    def test_left_out_shows_5_and_the_total(self):
        ctx = priced(**{f"C{i}": 500 for i in range(7)})
        md = rarity_md(self.result("cost", ctx=ctx, budget_usd=1000, blacklist=list(ctx.countries)))
        self.assertEqual(md.count(": on your blacklist"), 5)
        self.assertIn("7 in total, the first 5 are named.", md)

    def test_what_would_fill_the_list_has_one_row_per_must(self):
        result = self.result("residence", "religion", **CONFLICT)
        self.assertEqual({key: sorted(names) for key, names in result["fill"].items()},
                         {"residence": ["Mab", "Mib"], "religion": ["Cho", "Nou"]})
        md = rarity_md(result)
        self.assertIn("## What would fill the list", md)
        self.assertIn(f"| residence | 2: {', '.join(result['fill']['residence'])} |", md)

    def test_what_would_fill_the_list_names_the_first_three_by_total(self):
        ctx = priced(Abel=1900, Bram=1500, Cato=1100, Dina=1300)
        result = self.result("cost", ctx=ctx, budget_usd=1000)
        self.assertEqual(result["fill"], {"cost": ["Cato", "Dina", "Abel", "Bram"]})
        self.assertIn("| cost | 4: Cato, Dina, Abel |", rarity_md(result))

    def test_a_change_that_brings_nothing_shows_only_the_zero(self):
        ctx = priced(Abel=1900)
        self.assertIn("| cost | 0 |", rarity_md(self.result("cost", ctx=ctx, budget_usd=1000, blacklist=["Abel"])))

    def test_an_extra_category_gets_its_row(self):
        extra = [{"key": "dogs", "label": "Dogs", "importance": "must"}]
        result = rarity(wanting(custom_categories=extra), made_up(), custom={"dogs": {"MA": 9, "MB": 1}})
        self.assertEqual(len(result["fill"]["custom:dogs"]), 5)
        self.assertIn(f"| Dogs | 5: {', '.join(result['fill']['custom:dogs'][:3])} |", rarity_md(result))

    def test_neither_section_without_a_must_or_with_5_listed(self):
        for result in (self.result(), self.result("cost", ctx=priced(**{f"C{i}": 500 for i in range(5)}),
                                                  budget_usd=1000)):
            md = rarity_md(result)
            self.assertNotIn("What would fill the list", md)
            self.assertNotIn("still left out", md)

    def test_closest_are_ordered_by_the_money_above_the_budget(self):
        ctx = priced(Abel=3000, Bram=1500, Cato=2000)
        md = rarity_md(self.result("cost", ctx=ctx, budget_usd=1000))
        self.assertIn("3 countries miss 1 of your conditions:", md)
        rows = [line for line in md.splitlines() if "USD above)" in line]
        self.assertEqual([r.split(":")[0] for r in rows], ["- Bram", "- Cato", "- Abel"])
        self.assertIn("(500 USD above)", rows[0])

    def test_closest_says_how_many_there_are(self):
        ctx = priced(**{f"C{i}": 1100 + i for i in range(7)})
        md = rarity_md(self.result("cost", ctx=ctx, budget_usd=1000))
        self.assertIn("7 countries miss 1 of your conditions, the first 5:", md)

    def test_a_budget_that_is_not_a_must_is_still_counted(self):
        ctx = priced(Abel=3000, Bram=900, Cato=None)
        line = ("Living cost within your budget of 1,000 USD a month: 2 of 3 countries, "
                "1 of them only because the number is missing.")
        for level in ("very", "nice"):
            a = wanting(budget_usd=1000)
            a["importance"]["cost"] = level
            self.assertIn(line, rarity_md(rarity(a, ctx)))
        for level in ("must", "none"):
            a = wanting(budget_usd=1000)
            a["importance"]["cost"] = level
            self.assertNotIn("Living cost within your budget", rarity_md(rarity(a, ctx)))



class LeftOutBeforeTest(unittest.TestCase):
    LINE = "Left out before your conditions count: "

    def test_counts_each_reason(self):
        ctx = made_up()
        ctx.countries["MB"]["facts"]["conflict_risk"]["value"] = "active_war"
        md = rarity_md(rarity(wanting(blacklist=["CH"]), ctx))
        self.assertIn(self.LINE + "1 automatic exclusions, 1 on your blacklist.", md)

    def test_said_also_when_the_ranking_lists_none(self):
        md = rarity_md(rarity(wanting("residence", "religion", blacklist=list(made_up().countries), **CONFLICT),
                              made_up()))
        self.assertIn("The ranking will list 0 of 5.", md)
        self.assertIn(self.LINE + "6 on your blacklist.", md)

    def test_a_residence_must_follows_the_ranking_but_the_condition_counts_the_country(self):
        ctx = made_up()
        ctx.countries["CH"]["facts"]["residence_routes"] = {
            "value": [{"type": "digital_nomad", "min_income_usd_month": 100, "leads_to_pr": False}],
            "date": "2026-02"}
        result = rarity(wanting("residence"), ctx)
        self.assertEqual(result["alone"][0]["count"], 2)
        self.assertEqual(result["livable"], 1)
        self.assertEqual([r["name"] for r in result["left_out"]], ["Cho"])

    def test_counts_without_a_budget(self):
        a = wanting()
        del a["budget_usd"]
        a["importance"]["cost"] = "none"
        self.assertNotIn("Living cost within", rarity_md(rarity(a, made_up())))



class GapToTheRankingTest(unittest.TestCase):
    def ctx(self, leads):
        ctx = made_up()
        ctx.countries["CH"]["facts"]["residence_routes"] = {
            "value": [{"type": "digital_nomad", "min_income_usd_month": 100, "leads_to_pr": leads}],
            "date": "2026-02"}
        return ctx

    def test_a_way_in_without_residence_is_counted_among_the_reasons(self):
        md = rarity_md(rarity(wanting("residence"), self.ctx(False)))
        self.assertIn("Also left out, though they meet every condition: "
                      "1 whose way in leads to no permanent residence.", md)

    def test_no_better_than_home_is_counted_among_the_reasons(self):
        ctx = made_up()
        ctx.countries["HO"] = place("Homeland", 0.9, False, 1)
        for code, score in (("HO", 6), ("CH", 2), ("NO", 9)):
            ctx.countries[code]["facts"]["schools_index"] = {"value": score, "date": "2026-02"}
        md = rarity_md(rarity(wanting(current_country="HO", why_move=["schools"]), ctx))
        self.assertIn("1 no better than Homeland on most of what you are leaving for", md)

    def test_both_are_named_when_no_country_meets_every_condition(self):
        ctx = self.ctx(False)
        ctx.countries["HO"] = place("Homeland", 0.1, False, 1)
        for code, score in (("HO", 6), ("MA", 2), ("MB", 3), ("CH", 9), ("NO", 9)):
            ctx.countries[code]["facts"]["schools_index"] = {"value": score, "date": "2026-02"}
        result = rarity(wanting("residence", "religion", "safety", current_country="HO", why_move=["schools"],
                                **CONFLICT), ctx)
        self.assertTrue(result["conflict"])
        self.assertIn("Also left out by the ranking: 2 no better than Homeland on most of what you are leaving for, "
                      "1 whose way in leads to no permanent residence.", rarity_md(result))

    def test_verified_scores_count_among_the_closest(self):
        ctx = made_up()
        ctx.countries["HO"] = place("Homeland", 0.1, False, 1, political_stability_pct=80)
        mine = wanting("residence", "religion", current_country="HO", why_move=["safety"], **CONFLICT)
        nearest = lambda verified: [n["code"] for n in rarity(mine, ctx, verified)["nearest"]]
        self.assertIn("NO", nearest({"NO": {"safety": 10}}))
        self.assertNotIn("NO", nearest({"NO": {"safety": 0}}))

    def test_the_closest_skip_a_way_in_without_residence(self):
        codes = lambda leads: [n["code"] for n in rarity(
            wanting("residence", "religion", religion_env="muslim_majority"), self.ctx(leads))["nearest"]]
        self.assertIn("CH", codes(True))
        self.assertNotIn("CH", codes(False))


if __name__ == "__main__":
    unittest.main()
