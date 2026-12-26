"""What the review before publishing found: wrong results a person would meet on the first day."""
import unittest

from tests.scoring_helpers import answers, context, country
from wtm import data
from wtm.knockouts import must_fail, residence_gate
from wtm.persona import build_answers
from wtm.rank import rank
from wtm.rarity import rarity, rarity_md
from wtm.scoring import citizenship_years, entry_for, score_category, visit_state
from wtm.validate import validate_answers
from tests import helpers


def nomad(**kw):
    return dict({"type": "digital_nomad", "min_income_usd_month": 1000, "min_funds_usd": None,
                 "min_investment_usd": None, "leads_to_pr": False, "excluded_nationalities": []}, **kw)


def removals(result):
    return {r.code: r.reason for r in result.removed}


class EntryTest(unittest.TestCase):
    def test_level_and_days_come_from_the_same_passport(self):
        """JJ enters CC for 14 days without a visa, II needs an e-visa: together they still give no 60 days free."""
        a = answers(nationalities=["JJ", "AA"], stay="short_visits", visit_days=60, entry_max="visa_free",
                    importance={"entry": "must"})
        ctx = context()
        self.assertIsNotNone(must_fail("entry", "CC", ctx.countries["CC"], a, ctx))
        self.assertLess(score_category("entry", "CC", ctx.countries["CC"], a, ctx), 10)

    def test_the_passport_with_enough_days_wins(self):
        a = answers(nationalities=["JJ", "GG"], stay="short_visits", visit_days=60, entry_max="visa_free")
        self.assertEqual((entry_for("CC", a, context()), visit_state("CC", a, context())), ("visa_free", None))

    def test_a_couple_visits_on_the_harder_of_two_passports(self):
        kw = dict(nationalities=["GG"], spouse_nationalities=["AA"], entry_max="visa_free")
        self.assertEqual(entry_for("CC", answers(stay="short_visits", visit_days=60, **kw), context()), "visa_required")
        self.assertEqual(entry_for("CC", answers(stay="over_5y", **kw), context()), "visa_free")


    def test_a_couple_is_the_same_in_either_order(self):
        ctx = context()
        for mine, other in ((["CC"], ["AA"]), (["AA"], ["CC"])):
            a = answers(nationalities=mine, spouse_nationalities=other, stay="short_visits", entry_max="visa_free",
                        importance={"entry": "must"}, auto_exclusions_kept=["CC"])
            self.assertIsNotNone(must_fail("entry", "CC", ctx.countries["CC"], a, ctx), mine)

    def test_a_spouse_passport_missing_from_the_table_is_unknown(self):
        kw = dict(spouse_nationalities=["ZZ"], stay="short_visits")
        self.assertIsNone(entry_for("CC", answers(nationalities=["GG"], **kw), context()))
        self.assertEqual(entry_for("CC", answers(nationalities=["AA"], entry_max="visa_free", **kw), context()),
                         "visa_required")


class CitizenshipTest(unittest.TestCase):
    def test_years_for_the_nationality(self):
        spain = country(naturalization_years=10, dual_citizenship="restricted")
        years = lambda code, *passports: citizenship_years(code, spain, answers(nationalities=list(passports)))
        self.assertEqual(years("ES", "BR"), 2)
        self.assertEqual(years("ES", "EG"), 10)
        self.assertEqual(years("PT", "BR"), 7)
        self.assertEqual(years("PT", "EG", "DE"), 7)
        self.assertIsNone(citizenship_years("ES", country(naturalization_years=None), answers(nationalities=["BR"])))
        a = answers(nationalities=["BR"], citizenship_within=5)
        self.assertIsNone(must_fail("citizenship", "ES", spain, a, context()))

    def test_the_stored_sources_say_so(self):
        real = data.load_countries(helpers.SKILL_DIR / "data" / "countries.json")
        self.assertIn("2 years for Latin American", real["ES"]["facts"]["naturalization_years"]["source"])
        self.assertIn("7 for EU and CPLP", real["PT"]["facts"]["naturalization_years"]["source"])


class RouteTest(unittest.TestCase):
    def gate(self, route, **kw):
        return residence_gate("XX", country(residence_routes=[route]), answers(**kw))[0]

    def test_a_permit_that_ends_too_soon_does_not_open_a_long_stay(self):
        self.assertFalse(self.gate(nomad(max_months=6)))
        self.assertFalse(self.gate(nomad(max_months=24), stay="3_to_5y"))
        self.assertTrue(self.gate(nomad(max_months=36), stay="3_to_5y"))
        self.assertTrue(self.gate(nomad(max_months=6), stay="up_to_3y"))
        self.assertTrue(self.gate(nomad(max_months=24, leads_to_pr=True)))
        self.assertTrue(self.gate(nomad()))
        self.assertTrue(self.gate(nomad(max_months=6), assumed={"stay": "over_5y"}))
        job = dict(nomad(max_months=30), type="job_seeker", min_income_usd_month=None)
        self.assertTrue(self.gate(job, income_source="job_seeker"))

    def test_the_reason_names_the_months(self):
        ctx = context()
        ctx.countries["CC"]["facts"]["residence_routes"] = country(residence_routes=[nomad(max_months=6)])[
            "facts"]["residence_routes"]
        a = answers(nationalities=["BB"], auto_exclusions_kept=["CC"])
        self.assertIn("ends after 6 months", removals(rank(a, {"cost": 100}, ctx))["CC"])
        self.assertIn("ends too soon", rarity_md(rarity(a, ctx)))

    def test_a_failed_route_check_is_not_the_blacklist(self):
        a = answers(nationalities=["BB"], route_failed=["CC"])
        self.assertIn("route check", removals(rank(a, {"cost": 100}, context()))["CC"])


class BudgetTest(unittest.TestCase):
    def test_a_budget_of_zero_is_refused(self):
        self.assertTrue(any("budget_usd" in p for p in validate_answers(answers(budget_usd=0))))

    def test_the_headline_counts_missing_numbers(self):
        ctx = context()
        for c in ctx.countries.values():
            c["facts"].pop("cost_single_usd", None)
        text = rarity_md(rarity(answers(budget_usd=1, importance={"cost": "must"}), ctx))
        self.assertRegex(text, r"countries meet every condition, \d+ of them only because a fact is missing")


class ProfileTest(unittest.TestCase):
    def test_early_career_counts_work_permits_only_for_job_seekers(self):
        personas = data.load_json(helpers.SKILL_DIR / "data" / "personas.json")
        given = {"nationalities": ["IN"], "current_country": "IN", "languages": ["en"], "monthly_income_usd": 900,
                 "savings_usd": 5000, "family": "single", "why_move": []}
        for source, need in (("job_seeker", "yes"), ("student", "maybe"), ("remote_job", "no"),
                             ("freelance_business", "no")):
            got = build_answers("early_career", dict(given, income_source=source), personas)[0]
            self.assertEqual(got["need_local_job"], need, source)


class SharedStayTest(unittest.TestCase):
    def test_the_two_zones_have_their_own_rule(self):
        ctx = context()
        a = answers(nationalities=["BB"], stay="short_visits", auto_exclusions_kept=["CC"])
        for zone, flag in (("schengen", "shared-90-180:schengen"), ("ca4", "shared-90:ca4")):
            ctx.countries["CC"]["facts"]["short_stay_zone"] = country(short_stay_zone=zone)["facts"]["short_stay_zone"]
            self.assertIn(flag, next(r for r in rank(a, {"cost": 100}, ctx).ranked if r.code == "CC").flags)
        couple = answers(nationalities=["CC"], spouse_nationalities=["BB"], stay="short_visits",
                         auto_exclusions_kept=["CC"])
        self.assertIn("shared-90:ca4", next(r for r in rank(couple, {"cost": 100}, ctx).ranked if r.code == "CC").flags)
        mine = rank(answers(nationalities=["CC"], stay="short_visits", auto_exclusions_kept=["CC"]), {"cost": 100}, ctx)
        self.assertFalse([f for r in mine.ranked if r.code == "CC" for f in r.flags if f.startswith("shared")])


if __name__ == "__main__":
    unittest.main()
