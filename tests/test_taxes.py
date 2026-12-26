"""What a newcomer pays: income tax by where the money comes from, sales tax and customs."""

import unittest

from tests.scoring_helpers import answers, context, country
from wtm.knockouts import must_fail
from wtm.scoring import score_category
from wtm.taxes import tax_take, tax_text


def taxed(income=(10, 20, 30), sales=25, tariff=5, work="yes", pension="yes"):
    facts = {"income_tax_pct": dict(zip(("12000", "36000", "72000"), income)), "sales_tax_pct": sales,
             "foreign_income_taxed": {"work": work, "pension": pension}}
    if tariff is not None:
        facts["import_tariff_pct"] = tariff
    return country(**facts)


class TaxTakeTest(unittest.TestCase):
    def take(self, c, **kw):
        return tax_take(c, answers(**{"monthly_income_usd": 3000, "budget_usd": 1500, **kw}))

    def test_remote_worker_pays_income_tax_sales_tax_and_customs(self):
        # 36,000 a year at 20%. Half of 18,000 spent carries 25% sales tax, a fifth is imported at 5%.
        got = self.take(taxed())
        self.assertAlmostEqual(got.income, 20)
        self.assertAlmostEqual(got.sales, 100 * 18000 * 0.5 * 25 / 125 / 36000)
        self.assertAlmostEqual(got.customs, 100 * 18000 * 0.2 * 5 / 105 / 36000)
        self.assertAlmostEqual(got.total, got.income + got.sales + got.customs)

    def test_work_from_abroad_can_be_free_of_income_tax(self):
        self.assertEqual(self.take(taxed(work="no")).income, 0)

    def test_a_pensioner_follows_the_pension_rule(self):
        c = taxed(work="yes", pension="no")
        self.assertEqual(self.take(c, income_source="retired_passive").income, 0)
        self.assertEqual(self.take(c, income_source="remote_job").income, 20)

    def test_only_the_money_brought_in_is_taxed(self):
        # 12,000 of 36,000 is brought in to live on, at 10%.
        got = self.take(taxed(work="remitted"), budget_usd=1000)
        self.assertAlmostEqual(got.income, 100 * 1200 / 36000)

    def test_a_rule_that_is_not_settled_counts_as_taxed(self):
        self.assertEqual(self.take(taxed(work="unclear")).income, 20)
        self.assertIn("not settled", tax_text(taxed(work="unclear"), answers()))

    def test_a_local_job_is_taxed_there_whatever_happens_to_money_from_abroad(self):
        for kw in ({"income_source": "job_seeker"}, {"need_local_job": "yes"}):
            got = self.take(taxed(work="no", pension="no"), monthly_income_usd=100, **kw)
            self.assertAlmostEqual(got.income, 20)

    def test_the_rate_moves_with_the_income(self):
        self.assertAlmostEqual(self.take(taxed(), monthly_income_usd=2000).income, 15)
        self.assertAlmostEqual(self.take(taxed(), monthly_income_usd=500).income, 10)
        self.assertAlmostEqual(self.take(taxed(), monthly_income_usd=20000).income, 30)

    def test_nobody_spends_more_than_is_left_after_tax(self):
        got = self.take(taxed(), budget_usd=9000)
        self.assertAlmostEqual(got.sales, 80 * 0.5 * 25 / 125)

    def test_somebody_without_income_pays_only_on_what_they_spend(self):
        got = self.take(taxed(), monthly_income_usd=0, budget_usd=1000)
        self.assertEqual(got.income, 0)
        self.assertAlmostEqual(got.sales, 100 * 0.5 * 25 / 125)

    def test_no_money_figures_at_all_uses_the_middle_income(self):
        got = self.take(taxed(), monthly_income_usd=0, budget_usd=None)
        self.assertEqual(got.income, 0)
        self.assertAlmostEqual(got.sales, 10)

    def test_customs_are_left_out_when_unknown(self):
        self.assertEqual(self.take(taxed(tariff=None)).customs, 0)
        self.assertIn("customs not known", tax_text(taxed(tariff=None), answers()))

    def test_no_answer_without_the_two_main_facts(self):
        self.assertIsNone(tax_take(country(sales_tax_pct=5), answers()))
        self.assertIsNone(score_category("taxes", "AA", country(sales_tax_pct=5), answers(), context()))

    def test_a_rate_nobody_could_settle_gives_no_answer(self):
        c = taxed()
        c["facts"]["income_tax_pct"]["value"] = None
        self.assertIsNone(tax_take(c, answers()))

    def test_a_fact_this_person_does_not_need_may_be_missing(self):
        no_rates = taxed(work="no")
        no_rates["facts"]["income_tax_pct"]["value"] = None
        self.assertEqual(self.take(no_rates).income, 0)
        self.assertAlmostEqual(self.take(no_rates, monthly_income_usd=0).sales, 10)
        no_rule = taxed()
        del no_rule["facts"]["foreign_income_taxed"]
        self.assertEqual(self.take(no_rule, income_source="job_seeker").income, 20)
        self.assertIsNone(self.take(no_rule))

    def test_an_unsettled_rule_is_only_named_when_there_is_income(self):
        a = answers(monthly_income_usd=0, budget_usd=1500)
        self.assertNotIn("not settled", tax_text(taxed(work="unclear", pension="unclear"), a))

    def test_at_home_the_income_is_local_and_the_real_one(self):
        home = taxed(work="no", pension="no")
        self.assertEqual(tax_take(home, answers(income_source="retired_passive", monthly_income_usd=3000), True).income, 20)
        seeker = answers(income_source="job_seeker", monthly_income_usd=1000, budget_usd=700)
        self.assertEqual(tax_take(home, seeker, True).income, 10)
        self.assertEqual(tax_take(home, seeker).income, 20)

    def test_text_has_the_numbers(self):
        a = answers(monthly_income_usd=3000, budget_usd=1500)
        self.assertEqual(tax_text(taxed(), a),
                         "about 25 of every 100 USD: income tax 20, sales tax 5, customs 0.5")


class TaxScoreTest(unittest.TestCase):
    def score(self, pref, income):
        c = taxed(income=(income,) * 3, sales=0, tariff=0)
        return score_category("taxes", "AA", c, answers(taxes=pref), context())

    def test_low(self):
        self.assertEqual([self.score("low", t) for t in (0, 20, 40, 60)], [10, 5, 0, 0])

    def test_balanced_only_minds_high_taxes(self):
        self.assertEqual([self.score("balanced", t) for t in (0, 20, 30, 40, 60)], [10, 10, 5, 0, 0])

    def test_high_is_fine(self):
        self.assertEqual(self.score("high_ok", 60), 10)

    def test_must_have(self):
        def fails(pref, income):
            return must_fail("taxes", "AA", taxed(income=(income,) * 3, sales=0, tariff=0), answers(taxes=pref), context())
        self.assertIsNone(fails("low", 20))
        self.assertIn("about 21 of every 100 USD", fails("low", 21))
        self.assertIsNone(fails("balanced", 30))
        self.assertIn("more than you want", fails("balanced", 31))
        self.assertIsNone(fails("high_ok", 60))
        # The reason shows whole numbers, so a country is not left out for "about 20, more than you want (20)".
        self.assertIsNone(fails("low", 20.4))
        self.assertIsNone(fails("balanced", 30.4))


if __name__ == "__main__":
    unittest.main()
