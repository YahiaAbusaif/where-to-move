import unittest

from tests.scoring_helpers import answers, context, country
from wtm.constants import (
    CPI_BANDS,
    EQUAL_LAW_BANDS,
    LOWEST_THIRD,
    STABILITY_BANDS,
    VOICE_BANDS,
    WGI_RL_BANDS,
)
from wtm.scoring import (
    band_points,
    family_points,
    chosen_family,
    household_multiplier,
    justice_parts,
    score_category,
    score_flags,
)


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

    def test_citizenship_without_the_visa_table_leaves_passport_strength_out(self):
        c = country(naturalization_years=5, dual_citizenship="restricted")
        self.assertEqual(sc("citizenship", c, strength={"BB": 120}), 6)
        self.assertEqual(sc("citizenship", c, strength={}), 7.5)

    def test_citizenship_without_path_is_0(self):
        c = country(naturalization_years=None, dual_citizenship="yes")
        self.assertEqual(sc("citizenship", c, strength={"AA": 160}), 0)

    # 5 years, dual allowed and 160 destinations: 10 before any family fact.
    def family(self, chosen, path=5, **facts):
        c = country(naturalization_years=path, dual_citizenship="yes", **facts)
        return sc("citizenship", c, strength={"AA": 160}, family_citizenship=chosen)

    def test_family_citizenship_takes_three_tenths(self):
        self.assertAlmostEqual(self.family(["birth"], citizenship_by_birth="no"), 7)
        self.assertAlmostEqual(self.family(["birth"], citizenship_by_birth="conditional"), 0.7 * 10 + 0.3 * 5)
        self.assertAlmostEqual(
            self.family(["birth", "children"], citizenship_by_birth="yes", children_follow="later"),
            0.7 * 10 + 0.3 * 7.5)

    def test_family_citizenship_reads_each_spouse(self):
        follows = {"wife": "with_you", "husband": "no"}
        self.assertAlmostEqual(self.family(["wife"], spouse_follows=follows), 10)
        self.assertAlmostEqual(self.family(["husband"], spouse_follows=follows), 7)

    def test_a_single_parent_has_no_spouse_points(self):
        picked = answers(family="single_children", family_citizenship=["birth", "children", "wife", "husband"])
        self.assertEqual(chosen_family(picked), ["birth", "children"])

    def test_family_citizenship_without_a_choice_changes_nothing(self):
        for chosen in (None, []):
            self.assertEqual(self.family(chosen, citizenship_by_birth="no"), 10)

    def test_family_citizenship_uses_only_known_points(self):
        for facts in ({}, {"children_follow": None, "spouse_follows": None}):
            c = country(citizenship_by_birth="no", **facts)
            self.assertEqual(family_points(c, ["birth", "children", "wife"]), (0, ["children", "wife"]))
            self.assertEqual(self.family(["children", "husband"], **facts), 10)
        self.assertEqual(family_points(country(), []), (None, []))

    def test_family_citizenship_flags_an_unknown_point(self):
        c = country(citizenship_by_birth="yes", children_follow=None)
        flags = score_flags("citizenship", c, answers(family_citizenship=["birth", "children"]))
        self.assertEqual(flags, ["unknown-family-citizenship"])
        self.assertEqual(score_flags("citizenship", c, answers(family_citizenship=["birth"])), [])
        self.assertEqual(score_flags("citizenship", c, answers()), [])

    def test_family_citizenship_leaves_no_path_and_own_passport_alone(self):
        self.assertEqual(self.family(["birth"], path=None, citizenship_by_birth="yes"), 0)
        c = country(naturalization_years=5, dual_citizenship="yes", citizenship_by_birth="no")
        self.assertEqual(sc("citizenship", c, code="BB", nationalities=["BB"], family_citizenship=["birth"]), 10)

    def test_household_multiplier(self):
        self.assertEqual(household_multiplier({"family": "married_children"}), 2.1)
        self.assertEqual(household_multiplier({"family": "single_children"}), 1.6)
        self.assertEqual(household_multiplier({"family": "other"}), 1.0)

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

    def test_band_points(self):
        bands = (60, 45, 34, 26)
        for value, points in ((60, 10), (59, 7.5), (45, 7.5), (34, 5), (33, 2.5), (26, 2.5), (25, 0)):
            self.assertEqual(band_points(value, bands), points, value)

    def test_justice_uses_the_calibrated_limits(self):
        self.assertEqual(CPI_BANDS, (60, 45, 34, 26))
        self.assertEqual(EQUAL_LAW_BANDS, (0.905, 0.807, 0.605, 0.336))
        self.assertEqual(VOICE_BANDS, (74.3, 62.1, 49.3, 35.1))
        self.assertEqual(LOWEST_THIRD, {"cpi": 33, "wgi_rule_of_law": 48.1,
                                        "equal_law_index": 0.545, "voice_score": 44.0})
        parts = justice_parts(country(cpi=45, wgi_rule_of_law=WGI_RL_BANDS[1], equal_law_index=0.807,
                                      voice_score=49.3), answers())
        self.assertEqual(parts, {"corruption": 7.5, "same_law": 7.5, "speech": 5})

    def test_justice_mean_of_chosen_parts(self):
        c = country(cpi=60, wgi_rule_of_law=63, equal_law_index=0.199, voice_score=26)
        self.assertEqual(sc("rule_of_law", c, justice=["corruption"]), 10)
        self.assertEqual(sc("rule_of_law", c, justice=["same_law"]), 3.75)  # 7.5 and 0
        self.assertAlmostEqual(sc("rule_of_law", c), (10 + 3.75 + 0) / 3)
        self.assertAlmostEqual(sc("rule_of_law", c, justice=[]), (10 + 3.75 + 0) / 3)

    def test_justice_uses_only_the_numbers_present(self):
        c = country(cpi=60, wgi_rule_of_law=None, equal_law_index=0.905)
        self.assertEqual(justice_parts(c, answers()), {"corruption": 10, "same_law": 10})
        self.assertEqual(sc("rule_of_law", c), 10)
        self.assertIsNone(sc("rule_of_law", c, justice=["speech"]))
        self.assertIsNone(sc("rule_of_law", country()))

    def test_partial_flag_when_a_chosen_part_has_no_data(self):
        c = country(cpi=60, voice_score=80)
        self.assertEqual(score_flags("rule_of_law", c, answers()), ["partial:rule_of_law"])
        self.assertEqual(score_flags("rule_of_law", c, answers(justice=["speech"])), [])
        self.assertEqual(score_flags("rule_of_law", country(), answers()), [])  # missing: covers it
        self.assertEqual(score_flags("safety", c, answers()), [])

    def test_law_indexes_that_disagree_are_flagged(self):
        c = country(cpi=60, wgi_rule_of_law=63, equal_law_index=0.605, voice_score=80)  # 7.5 and 5
        self.assertEqual(score_flags("rule_of_law", c, answers()), [])
        c = country(cpi=60, wgi_rule_of_law=63, equal_law_index=0.336, voice_score=80)  # 7.5 and 2.5
        self.assertEqual(score_flags("rule_of_law", c, answers()), ["sources-disagree:rule_of_law"])
        self.assertEqual(score_flags("rule_of_law", c, answers(justice=["speech"])), [])

    def test_health_costs_change_healthcare_only_when_asked(self):
        c = country(healthcare_index=8, out_of_pocket_pct=35)
        self.assertEqual(sc("services", c, services=["healthcare"], health_costs=True), 7.1)
        self.assertEqual(sc("services", c, services=["healthcare"]), 8)
        self.assertEqual(sc("services", c, services=["healthcare"], health_costs=False), 8)

    def test_health_costs_without_the_number_or_the_service(self):
        c = country(healthcare_index=8, schools_index=6, utilities_index=9, transport_index=3)
        self.assertEqual(sc("services", c, services=["healthcare"], health_costs=True), 8)
        c = country(healthcare_index=8, schools_index=6, out_of_pocket_pct=35)
        self.assertEqual(sc("services", c, services=["schools"], health_costs=True), 6)

    def test_health_costs_count_when_no_service_is_chosen(self):
        c = country(healthcare_index=8, schools_index=6, utilities_index=9, transport_index=3,
                    out_of_pocket_pct=100)
        self.assertEqual(sc("services", c, health_costs=True), 5.9)  # (5.6 + 6 + 9 + 3) / 4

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
