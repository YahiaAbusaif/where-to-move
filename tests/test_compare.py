import ast
import re
import unittest

from tests import helpers
from tests.scoring_helpers import answers, context, country
from wtm import compare

BANNED = re.compile(r"\b(cheap|expensive|safe|dangerous|strong|weak)\b", re.I)
# References no person reads as output, with the reason.
NOT_SHOWN = {
    "research-rubric.md": "scale definitions for maintainers who research facts",
}


def table_rows(md):
    """{label: (there, home, against)} of one comparison block."""
    rows = {}
    for line in md.splitlines():
        cells = [c.strip() for c in line.strip("|").split("|")]
        if line.startswith("|") and len(cells) == 4:
            rows[cells[0]] = tuple(cells[1:])
    return rows


def two_countries(home_facts, there_facts):
    ctx = context()
    ctx.countries = {"AA": dict(country(**home_facts), name="Homeland"),
                     "BB": dict(country(**there_facts), name="Thereland")}
    return ctx


class HousingRangeTest(unittest.TestCase):
    def test_housing_range_uses_both_ratios(self):
        home = country(cost_single_usd=400, housing_level=6)
        there = country(cost_single_usd=1600, housing_level=48)
        self.assertEqual(compare.housing_range(250, there, home), (1000, 2000))

    def test_housing_range_with_one_ratio(self):
        home = country(cost_single_usd=400)
        there = country(cost_single_usd=1600, housing_level=48)
        self.assertEqual(compare.housing_range(250, there, home), (700, 1300))

    def test_housing_range_without_rent_or_ratio(self):
        home, there = country(cost_single_usd=400), country(cost_single_usd=1600)
        self.assertIsNone(compare.housing_range(None, there, home))
        self.assertIsNone(compare.housing_range(0, there, home))
        self.assertIsNone(compare.housing_range(250, country(), home))
        self.assertIsNone(compare.housing_range(250, there, country(cost_single_usd=0)))


class ComparisonTest(unittest.TestCase):
    HOME = {"cost_single_usd": 400, "housing_level": 6, "homicide_rate": 1.31, "conflict_risk": "none",
            "cpi": 30, "equal_law_index": 0.299, "healthcare_index": 7.1, "inflation_pct": 14.1}
    THERE = {"cost_single_usd": 1600, "housing_level": 48, "homicide_rate": 0.72, "conflict_risk": "tension",
             "cpi": 42, "equal_law_index": 0.807, "healthcare_index": 7.1, "inflation_pct": 2.3,
             "voice_score": 81.1}

    def block(self, codes=("BB",), home=None, there=None, **overrides):
        ctx = two_countries(self.HOME if home is None else home, self.THERE if there is None else there)
        return compare.comparison_md(list(codes), answers(**overrides), ctx)

    FAMILY_ROWS = ("A child born there is a citizen", "Your children become citizens",
                   "Your wife or husband becomes a citizen")

    def test_family_citizenship_rows_only_when_chosen(self):
        home = dict(self.HOME, citizenship_by_birth="no", children_follow="yes",
                    spouse_follows={"wife": "with_you", "husband": "no"})
        there = dict(self.THERE, citizenship_by_birth="conditional", children_follow=None,
                     spouse_follows={"wife": "with_you", "husband": "no"})
        self.assertNotIn(self.FAMILY_ROWS[0], table_rows(self.block(home=home, there=there)))
        md = self.block(home=home, there=there, family_citizenship=["birth", "children", "wife", "husband"])
        rows = table_rows(md)
        self.assertEqual(rows[self.FAMILY_ROWS[0]], ("only if a parent lives there legally", "no", "different"))
        self.assertEqual(rows[self.FAMILY_ROWS[1]], ("no data", "with you", "no data"))
        self.assertEqual(rows[self.FAMILY_ROWS[2]],
                         ("wife with you, husband no", "wife with you, husband no", "same"))
        self.assertIn('"Later" means a separate step after you are a citizen.', md)

    FAMILY = {"citizenship_by_birth": "yes", "children_follow": "later",
              "spouse_follows": {"wife": "with_you", "husband": "no"}}

    def family_rows(self, *points, **kw):
        md = self.block(home=dict(self.HOME, **self.FAMILY), there=dict(self.THERE, **self.FAMILY),
                        family_citizenship=list(points), **kw)
        return md, {label: values for label, values in table_rows(md).items() if label in self.FAMILY_ROWS}

    def test_only_the_rows_of_the_chosen_points(self):
        birth, children, spouse = self.FAMILY_ROWS
        self.assertEqual(list(self.family_rows("birth")[1]), [birth])
        self.assertEqual(list(self.family_rows("children")[1]), [children])
        self.assertEqual(self.family_rows("wife")[1], {spouse: ("wife with you", "wife with you", "same")})
        self.assertEqual(self.family_rows("husband")[1], {spouse: ("husband no", "husband no", "same")})

    def test_a_single_parent_sees_no_spouse_row(self):
        birth, children, _spouse = self.FAMILY_ROWS
        rows = self.family_rows("birth", "children", "wife", "husband", family="single_children")[1]
        self.assertEqual(list(rows), [birth, children])

    def test_no_family_rows_for_a_country_whose_passport_they_hold(self):
        md, rows = self.family_rows("birth", nationalities=["BB"])
        self.assertEqual(rows, {})
        self.assertNotIn('"Later" means', md)

    def test_schools_and_years_to_residence_and_citizenship(self):
        rows = table_rows(self.block(
            home={"schools_index": 2.7, "pr_path": True, "pr_years": 9, "naturalization_years": 5},
            there={"schools_index": 6.4, "pr_path": True, "pr_years": 0, "naturalization_years": 8}))
        self.assertEqual(rows["Schools, 0 to 10"], ("6.4", "2.7", "+3.7"))
        self.assertEqual(rows["Years to permanent residence"], ("from the start, on some routes", "not compared", "not compared"))
        self.assertEqual(rows["Years to citizenship"], ("8", "not compared", "not compared"))

    def test_years_with_no_path_unknown_or_an_own_passport(self):
        rows = table_rows(self.block(there={"pr_path": False, "pr_years": None, "naturalization_years": None}))
        self.assertEqual(rows["Years to permanent residence"][0], "no path")
        self.assertEqual(rows["Years to citizenship"][0], "no path")
        rows = table_rows(self.block(there={"pr_path": True, "pr_years": None}))
        self.assertEqual(rows["Years to permanent residence"][0], "no data")
        self.assertEqual(rows["Years to citizenship"][0], "no data")
        rows = table_rows(self.block(nationalities=["BB"]))
        self.assertEqual(rows["Years to citizenship"][0], "you hold the passport")

    def test_years_that_do_not_count_by_their_way_in(self):
        def years(leads, **facts):
            there = dict({"pr_path": True, "pr_years": 10, "naturalization_years": 5}, **facts)
            there["residence_routes"] = [
                {"type": "digital_nomad", "min_income_usd_month": 1000, "leads_to_pr": leads}]
            rows = table_rows(self.block(there=there))
            return rows["Years to permanent residence"][0], rows["Years to citizenship"][0]

        self.assertEqual(years(True), ("10", "5"))
        self.assertEqual(years(False), ("10, not by your way in", "5, not by your way in"))
        self.assertEqual(years(False, pr_years=0),
                         ("from the start, on some routes, not by your way in", "5, not by your way in"))
        self.assertEqual(years(False, pr_path=False, naturalization_years=None), ("no path", "no path"))
        self.assertEqual(years(False, pr_years=None)[0], "no data")

    def test_a_second_passport_row_only_when_citizenship_counts(self):
        there = dict(self.THERE, dual_citizenship="no")
        label = "You may keep your other passport"
        levels = dict(answers()["importance"])
        rows = table_rows(self.block(there=there, importance=dict(levels, citizenship="nice")))
        self.assertEqual(rows[label], ("no", "not compared", "not compared"))
        there["dual_citizenship"] = "restricted"
        rows = table_rows(self.block(there=there, importance=dict(levels, citizenship="must")))
        self.assertEqual(rows[label][0], "with limits")
        self.assertEqual(table_rows(self.block(importance=dict(levels, citizenship="nice")))[label][0], "no data")
        self.assertNotIn(label, table_rows(self.block(there=there, importance=dict(levels, citizenship="none"))))
        self.assertNotIn(label, table_rows(self.block(there=there, nationalities=["BB"])))

    ROUTE = {"type": "retirement", "min_income_usd_month": None, "min_funds_usd": None, "min_investment_usd": None,
             "min_age": None, "leads_to_pr": True, "excluded_nationalities": []}

    def test_the_text_behind_the_way_in_stands_at_the_end(self):
        there = dict(self.THERE, residence_routes=[self.ROUTE])
        md = self.block(there=there, income_source="retired_passive")
        text = md.split("## What the way in asks for", 1)[1]
        self.assertIn("- **Thereland**, retirement (amount unknown): test", text)

    def test_no_text_where_no_route_is_needed(self):
        there = dict(self.THERE, residence_routes=[self.ROUTE])
        cases = ({"nationalities": ["BB"]}, {"stay": "short_visits"}, {"spouse_nationalities": ["BB"]})
        for case in cases:
            with self.subTest(case):
                md = self.block(there=there, income_source="retired_passive", **case)
                self.assertNotIn("## What the way in asks for", md)
        self.assertNotIn("## What the way in asks for", self.block(income_source="retired_passive"))

    def test_no_budget_is_needed(self):
        a = answers()
        del a["budget_usd"]
        md = compare.comparison_md(["BB"], a, two_countries(self.HOME, self.THERE))
        self.assertIn("Living cost for the household a month (USD)", md)

    def test_housing_says_what_it_is(self):
        self.assertIn("Housing like yours a month (USD), average of long-standing tenants",
                      table_rows(self.block()))

    def test_rows_in_order(self):
        self.assertEqual(list(table_rows(self.block()))[2:], [
            "Living cost for the household a month (USD)",
            "Housing like yours a month (USD), average of long-standing tenants",
            "Taxes out of every 100 USD",
            "Homicides per 100,000",
            "Conflict",
            "Political stability, 0 to 100",
            "Corruption index, 0 to 100, higher is less corrupt",
            "Rule of law, 0 to 100",
            "Equality before the law, 0 to 100",
            "Freedom to speak, 0 to 100",
            "Healthcare coverage, 0 to 100",
            "Schools, 0 to 10",
            "Health costs patients pay (%)",
            "Power, water and internet, 0 to 100",
            "Unemployment (%)",
            "Inflation (%)",
            "Coldest month (°C)",
            "Hottest month (°C)",
            "Years to permanent residence",
            "Years to citizenship",
        ])

    def test_numbers_next_to_home(self):
        md = self.block(family="married", rent_now_usd=250)
        rows = table_rows(md)
        self.assertIn("## Thereland compared with Homeland", md)
        self.assertEqual(rows["Measure"], ("Thereland", "Home (Homeland)", "Against home"))
        self.assertEqual(rows["Living cost for the household a month (USD)"], ("2,400", "600", "4.0 times"))
        self.assertEqual(rows["Housing like yours a month (USD), average of long-standing tenants"], ("1,000 to 2,000", "250", "4.0 to 8.0 times"))
        self.assertEqual(rows["Homicides per 100,000"], ("0.72", "1.31", "-0.59"))
        self.assertEqual(rows["Conflict"], ("tension", "none", "different"))
        self.assertEqual(rows["Corruption index, 0 to 100, higher is less corrupt"], ("42", "30", "+12"))
        self.assertEqual(rows["Equality before the law, 0 to 100"], ("80.7", "29.9", "+50.8"))
        self.assertEqual(rows["Healthcare coverage, 0 to 100"], ("71", "71", "same"))
        self.assertEqual(rows["Inflation (%)"], ("2.3", "14.1", "-11.8"))

    def test_missing_home_numbers_say_no_data(self):
        rows = table_rows(self.block(home={"cpi": 30}, rent_now_usd=250))
        self.assertEqual(rows["Living cost for the household a month (USD)"], ("1,600", "no data", "no data"))
        self.assertEqual(rows["Housing like yours a month (USD), average of long-standing tenants"], ("no data", "250", "no data"))
        self.assertEqual(rows["Homicides per 100,000"], ("0.72", "no data", "no data"))
        self.assertEqual(rows["Conflict"], ("tension", "no data", "no data"))
        self.assertEqual(rows["Freedom to speak, 0 to 100"], ("81.1", "no data", "no data"))
        self.assertEqual(rows["Unemployment (%)"], ("no data", "no data", "no data"))

    def test_no_rent_answer_leaves_housing_empty(self):
        rows = table_rows(self.block())
        self.assertEqual(rows["Housing like yours a month (USD), average of long-standing tenants"], ("no data", "no data", "no data"))

    def test_the_home_country_itself_shows_same(self):
        rows = table_rows(self.block(codes=("AA",), rent_now_usd=250))
        self.assertEqual(rows["Housing like yours a month (USD), average of long-standing tenants"], ("250", "250", "same"))
        self.assertEqual(rows["Living cost for the household a month (USD)"], ("400", "400", "same"))
        self.assertEqual(rows["Conflict"], ("none", "none", "same"))
        self.assertEqual(rows["Coldest month (°C)"], ("no data", "no data", "no data"))

    def test_another_reference_country_keeps_rent_with_the_country_it_is_paid_in(self):
        ctx = two_countries(self.HOME, self.THERE)
        ctx.countries["CC"] = dict(country(cost_single_usd=800), name="Passportland")
        md = compare.comparison_md(["BB"], answers(reference_country="CC", rent_now_usd=250), ctx)
        rows = table_rows(md)
        self.assertIn("Home is Passportland.", md)
        self.assertEqual(rows["Measure"], ("Thereland", "Home (Passportland)", "Against home"))
        self.assertEqual(rows["Living cost for the household a month (USD)"], ("1,600", "800", "2.0 times"))
        self.assertEqual(rows["Housing like yours a month (USD), average of long-standing tenants"],
                         ("1,000 to 2,000", "250 in Homeland", "4.0 to 8.0 times"))
        self.assertIn("rent you pay now in Homeland", md)

    def test_notes_come_once_under_the_first_block(self):
        ctx = two_countries(self.HOME, self.THERE)
        md = compare.comparison_md(["BB", "AA"], answers(), ctx)
        first, second = md.split("## Homeland compared with Homeland")
        for part in ("national averages", "newcomer usually pays more", "inside large countries"):
            self.assertIn(part, first)
            self.assertNotIn(part, second)


def shown_texts():
    """(where, text) for everything the engine and its templates can put in front of a person."""
    for path in sorted(helpers.SCRIPTS.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                yield f"{path.name}:{node.lineno}", node.value
    for path in sorted((helpers.SKILL_DIR / "references").glob("*.md")):
        if path.name not in NOT_SHOWN:
            lines = path.read_text(encoding="utf-8").splitlines()
            # Options describe the person's own wish.
            yield path.name, "\n".join(l for l in lines if not l.strip().startswith("Options:"))
    ctx = context()
    yield "comparison.md", compare.comparison_md(sorted(ctx.countries), answers(rent_now_usd=250), ctx)


class WordingTest(unittest.TestCase):
    def test_engine_messages_and_templates_follow_the_wording_rule(self):
        found = [f"{where}: {match.group(0)}" for where, text in shown_texts() for match in BANNED.finditer(text)]
        self.assertEqual(found, [])

    def test_the_wording_check_reads_every_source(self):
        seen = {where.split(":")[0] for where, _text in shown_texts()}
        for name in ("wtm.py", "compare.py", "knockouts.py", "reality-checks.md", "route-screen.md",
                     "deep-dive-template.md", "recommendation-template.md", "comparison.md"):
            self.assertIn(name, seen)


if __name__ == "__main__":
    unittest.main()
