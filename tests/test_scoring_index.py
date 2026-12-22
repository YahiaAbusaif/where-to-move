import unittest

from tests.scoring_helpers import answers, context, country
from wtm.constants import STABILITY_BANDS, WGI_RL_BANDS
from wtm.scoring import household_multiplier, score_category


def sc(key, c, code="AA", strength=None, **kw):
    return score_category(key, code, c, answers(**kw), context(strength))


class IndexScoringTest(unittest.TestCase):
    def test_own_passport_scores_citizenship_and_residence_10(self):
        c = country(pr_path=False, pr_years=None, naturalization_years=None, dual_citizenship="no")
        self.assertEqual(sc("citizenship", c, code="BB", nationalities=["ZZ", "BB"]), 10)
        self.assertEqual(sc("residence", c, code="BB", nationalities=["ZZ", "BB"]), 10)

    def test_residence(self):
        self.assertEqual(sc("residence", country(pr_path=True, pr_years=5)), 8)
        self.assertEqual(sc("residence", country(pr_path=False, pr_years=None)), 0)
        self.assertEqual(sc("residence", country(pr_path=True, pr_years=None)), 5)

    def test_citizenship_parts(self):
        c = country(naturalization_years=5, dual_citizenship="yes")
        self.assertEqual(sc("citizenship", c, strength={"AA": 120}), 9)

    def test_citizenship_without_path_is_0(self):
        c = country(naturalization_years=None, dual_citizenship="yes")
        self.assertEqual(sc("citizenship", c, strength={"AA": 160}), 0)

    def test_household_multiplier(self):
        self.assertEqual(household_multiplier("married_children"), 2.1)
        self.assertEqual(household_multiplier("other"), 1.0)

    def test_cost_ratio_bands(self):
        c = country(cost_single_usd=1200)
        self.assertEqual(sc("cost", c, family="married", budget_usd=2000), 6)

    def test_cost_over_budget(self):
        self.assertEqual(sc("cost", country(cost_single_usd=2700), budget_usd=2000), 0)

    def test_taxes_low_pref(self):
        self.assertEqual(sc("taxes", country(tax_revenue_pct_gdp=19), taxes="low"), 7)

    def test_taxes_balanced_outside_range(self):
        self.assertEqual(sc("taxes", country(tax_revenue_pct_gdp=36), taxes="balanced"), 7)

    def test_taxes_high_ok(self):
        self.assertEqual(sc("taxes", country(tax_revenue_pct_gdp=45), taxes="high_ok"), 10)

    def test_economy_takes_worse_part(self):
        c = country(currency_change_5y_pct=-20, inflation_pct=4)
        self.assertEqual(sc("economy", c), 6)

    def test_jobs(self):
        c = country(foreign_job_openness=2, unemployment_pct=6.5)
        self.assertEqual(sc("jobs", c), 9)

    def test_rule_of_law_cpi_only_without_wgi(self):
        c = country(cpi=75, wgi_rule_of_law=None)
        self.assertAlmostEqual(sc("rule_of_law", c), 8.33, places=2)

    def test_rule_of_law_uses_wgi_bands(self):
        c = country(cpi=75, wgi_rule_of_law=WGI_RL_BANDS[1])
        self.assertEqual(sc("rule_of_law", c), 8)

    def test_rule_of_law_wgi_top_and_bottom(self):
        top = country(cpi=75, wgi_rule_of_law=WGI_RL_BANDS[0])
        low = country(cpi=75, wgi_rule_of_law=WGI_RL_BANDS[3] - 1)
        self.assertEqual(sc("rule_of_law", top), 9)
        self.assertEqual(sc("rule_of_law", low), 5)

    def test_safety(self):
        c = country(homicide_rate=1.5, conflict_risk="tension", political_stability_pct=STABILITY_BANDS[1])
        self.assertEqual(sc("safety", c), 6)

    def test_stability_bands_from_constants(self):
        full = country(homicide_rate=0.5, conflict_risk="none", political_stability_pct=STABILITY_BANDS[0])
        half = country(homicide_rate=0.5, conflict_risk="none", political_stability_pct=STABILITY_BANDS[1])
        none = country(homicide_rate=0.5, conflict_risk="none", political_stability_pct=STABILITY_BANDS[1] - 1)
        self.assertEqual(sc("safety", full), 10)
        self.assertEqual(sc("safety", half), 9)
        self.assertEqual(sc("safety", none), 8)

    def test_services_chosen_mean(self):
        c = country(healthcare_index=8, schools_index=6, utilities_index=9, transport_index=3)
        self.assertEqual(sc("services", c, services=["healthcare", "schools"]), 7.0)

    def test_services_all_when_none_chosen(self):
        c = country(healthcare_index=8, schools_index=6, utilities_index=9, transport_index=3)
        self.assertEqual(sc("services", c), 6.5)

    def test_ownership_both(self):
        c = country(foreign_property="restricted", business_without_partner=True)
        self.assertEqual(sc("ownership", c, ownership=["property", "business"]), 7.5)

    def test_missing_fact_is_none(self):
        self.assertIsNone(sc("economy", country(inflation_pct=4)))


if __name__ == "__main__":
    unittest.main()
