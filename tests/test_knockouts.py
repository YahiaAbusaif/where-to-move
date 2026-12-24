import unittest

from tests.scoring_helpers import answers, context, country, free_movement
from wtm.knockouts import (
    investor_only,
    must_fail,
    must_unknown,
    proposed_exclusions,
    quality_floor,
    residence_gate,
    restricted_majority,
    route_no_pr,
    ways_in,
)


class MustFailTest(unittest.TestCase):
    def setUp(self):
        self.ctx = context()

    def mf(self, key, c=None, code="AA", **kw):
        if c is None:
            c = self.ctx.countries.get(code, country())
        return must_fail(key, code, c, answers(**kw), self.ctx)

    def test_cost_must_fails_over_budget(self):
        reason = self.mf("cost", country(cost_single_usd=2500), budget_usd=2000)
        self.assertIn("budget", reason)

    def test_cost_must_counts_a_single_parent_as_more_than_one_person(self):
        c = country(cost_single_usd=1300)
        self.assertIn("2,080", self.mf("cost", c, family="single_children", budget_usd=2000))

    def test_cost_within_budget_passes(self):
        self.assertIsNone(self.mf("cost", country(cost_single_usd=1500), budget_usd=2000))

    def test_entry_must_respects_max(self):
        self.assertIsNotNone(self.mf("entry", code="BB", nationalities=["AA"], entry_max="visa_free"))
        self.assertIsNone(self.mf("entry", code="BB", nationalities=["AA"], entry_max="on_arrival"))

    def test_citizenship_keep_nationality(self):
        c = country(naturalization_years=5, dual_citizenship="no")
        self.assertIsNotNone(self.mf("citizenship", c, keep_nationality=True))
        self.assertIsNone(self.mf("citizenship", c, keep_nationality=False))

    def test_citizenship_too_slow(self):
        c = country(naturalization_years=10, dual_citizenship="yes")
        self.assertIn("10", self.mf("citizenship", c, citizenship_within=5))

    def test_learn_any_language_never_fails(self):
        c = country(languages=[{"code": "ja", "share": 1.0, "official": True}])
        self.assertIsNone(self.mf("language", c, languages=["ar"], language={"mode": "learn_any"}))
        self.assertIsNotNone(self.mf("language", c, languages=["ar"], language={"mode": "speak"}))

    def test_distance_over_max(self):
        self.assertIsNotNone(self.mf("distance", code="BB", current_country="AA", max_flight_hours=4))
        self.assertIsNone(self.mf("distance", code="BB", current_country="AA", max_flight_hours=6))

    def test_services_reason_gives_the_number_and_the_limit(self):
        c = country(healthcare_index=3.5, schools_index=2, utilities_index=9)
        self.assertEqual(self.mf("services", c, services=["healthcare", "schools", "utilities"]),
                         "healthcare 3.5 is below 4, schools 2 is below 4")

    def test_missing_fact_never_fails(self):
        self.assertIsNone(self.mf("safety", country()))

    def religion(self, faith, shares, access="many", restrictions="high", env="practise_freely", **facts):
        c = country(religion_shares=shares, worship_access={"muslim": access, "hindu": access},
                    religious_restrictions=restrictions, **facts)
        a = answers(religion=faith, religion_env=env)
        return must_fail("religion", "AA", c, a, self.ctx), restricted_majority(c, a)

    def test_religion_high_restrictions_pass_for_the_majority_faith(self):
        self.assertEqual(self.religion("muslim", {"muslim": 0.5}), (None, True))
        self.assertEqual(self.religion("hindu", {"hindu": 0.8}), (None, True))

    def test_religion_high_restrictions_fail_every_other_faith(self):
        for faith, shares in (("muslim", {"muslim": 0.49}), ("christian", {"muslim": 0.9}),
                              ("none", {"none": 0.9}), ("other", {"other": 0.9}), ("prefer_not", {"muslim": 0.9})):
            reason, majority = self.religion(faith, shares)
            self.assertIn("restrictions", reason or "", faith)
            self.assertFalse(majority, faith)

    def test_religion_no_place_of_worship_still_fails_the_majority_faith(self):
        self.assertIn("place of worship", self.religion("muslim", {"muslim": 0.9}, access="none")[0])

    def test_religion_open_majority_passes_without_a_flag(self):
        for env in ("practise_freely", "muslim_majority"):
            self.assertEqual(self.religion("muslim", {"muslim": 0.9}, env=env,
                                           majority_practice_restricted=False), (None, False), env)

    def test_religion_restricted_majority_fails_when_restrictions_are_high(self):
        for env in ("practise_freely", "muslim_majority"):
            reason, _ = self.religion("muslim", {"muslim": 0.9}, env=env, majority_practice_restricted=True)
            self.assertIn("restrictions", reason or "", env)

    def test_religion_restricted_majority_is_flagged_below_high(self):
        self.assertEqual(self.religion("muslim", {"muslim": 0.9}, restrictions="some",
                                       majority_practice_restricted=True), (None, True))

    def test_religion_majority_flag_only_for_high_restrictions_when_practising_freely(self):
        self.assertEqual(self.religion("muslim", {"muslim": 0.9}, restrictions="some"), (None, False))
        self.assertEqual(self.religion("muslim", {"muslim": 0.9}, env="muslim_majority"), (None, False))

    def test_religion_open_majority_does_not_help_another_faith(self):
        reason, majority = self.religion("christian", {"muslim": 0.9}, majority_practice_restricted=False)
        self.assertIn("restrictions", reason or "")
        self.assertFalse(majority)

    def test_own_passport_country_never_fails_entry_residence_citizenship(self):
        c = country(pr_path=False, naturalization_years=None, dual_citizenship="no")
        kw = dict(code="BB", nationalities=["ZZ", "BB"], keep_nationality=True, citizenship_within=5, entry_max="visa_free")
        for key in ("entry", "residence", "citizenship"):
            self.assertIsNone(self.mf(key, c, **kw), key)


class JusticeMustTest(unittest.TestCase):
    def setUp(self):
        self.ctx = context()

    def must(self, c, **kw):
        return must_fail("rule_of_law", "AA", c, answers(**kw), self.ctx)

    def unknown(self, c, **kw):
        return must_unknown("rule_of_law", "AA", c, answers(**kw), self.ctx)

    def test_without_a_choice_checks_corruption_only(self):
        self.assertIsNone(self.must(country(cpi=34, voice_score=10, wgi_rule_of_law=1, equal_law_index=0)))
        self.assertEqual(self.must(country(cpi=33)), "corruption index 33 is 33 or lower")

    def test_on_speech(self):
        kw = {"justice": ["speech"]}
        self.assertEqual(self.must(country(voice_score=44.0, cpi=90), **kw),
                         "freedom to speak score 44 is 44 or lower")
        self.assertIsNone(self.must(country(voice_score=44.1, cpi=10), **kw))
        self.assertIsNone(self.must(country(cpi=10), **kw))

    def test_on_same_law_needs_every_index_at_the_lowest_third(self):
        kw = {"justice": ["same_law"]}
        self.assertEqual(
            self.must(country(wgi_rule_of_law=48.1, equal_law_index=0.545), **kw),
            "rule of law score 48.1 is 48.1 or lower, equality before the law index 0.545 is 0.545 or lower",
        )
        self.assertIsNone(self.must(country(wgi_rule_of_law=48.2, equal_law_index=0.1), **kw))
        self.assertIsNone(self.must(country(wgi_rule_of_law=10, equal_law_index=0.546), **kw))
        self.assertIn("rule of law score 10", self.must(country(wgi_rule_of_law=10), **kw))
        self.assertIn("index 0.1", self.must(country(wgi_rule_of_law=None, equal_law_index=0.1), **kw))
        self.assertIsNone(self.must(country(wgi_rule_of_law=None), **kw))

    def test_every_chosen_part_is_checked(self):
        c = country(cpi=20, wgi_rule_of_law=63, voice_score=20)
        reason = self.must(c, justice=["corruption", "same_law", "speech"])
        self.assertIn("corruption index 20", reason)
        self.assertIn("freedom to speak score 20", reason)
        self.assertIsNone(self.must(country(cpi=20, voice_score=80), justice=["speech"]))

    def test_a_checked_part_without_data_is_unknown(self):
        full = dict(cpi=60, wgi_rule_of_law=63, voice_score=80)
        self.assertFalse(self.unknown(country(**full), justice=["corruption", "same_law", "speech"]))
        self.assertTrue(self.unknown(country(wgi_rule_of_law=63, voice_score=80)))
        self.assertTrue(self.unknown(country(cpi=60), justice=["speech"]))
        self.assertTrue(self.unknown(country(cpi=60, wgi_rule_of_law=None), justice=["corruption", "same_law"]))
        self.assertFalse(self.unknown(country(cpi=60)))

    def test_other_categories_are_unknown_when_they_have_no_score(self):
        self.assertTrue(must_unknown("economy", "AA", country(), answers(), self.ctx))


class ResidenceGateTest(unittest.TestCase):
    def setUp(self):
        self.ctx = context()
        self.c = self.ctx.countries

    def test_gate_short_visits_pass(self):
        self.assertEqual(residence_gate("AA", self.c["AA"], answers(stay="short_visits", monthly_income_usd=0)), (True, []))

    def test_gate_own_passport_pass(self):
        self.assertEqual(residence_gate("BB", self.c["BB"], answers(nationalities=["BB"], monthly_income_usd=0)), (True, []))

    def test_gate_nomad_income_too_low(self):
        a = answers(income_source="remote_job", monthly_income_usd=2000, income_band_max=None)
        self.assertFalse(residence_gate("AA", self.c["AA"], a)[0])

    def test_gate_near_threshold(self):
        a = answers(income_source="remote_job", monthly_income_usd=1500, income_band_max=3000)
        self.assertEqual(residence_gate("AA", self.c["AA"], a), (True, ["near-threshold:digital_nomad"]))

    def test_gate_excluded_nationality(self):
        a = dict(income_source="retired_passive", monthly_income_usd=2000, age_band="60_plus", savings_usd=0)
        self.assertFalse(residence_gate("BB", self.c["BB"], answers(nationalities=["AA"], **a))[0])
        self.assertTrue(residence_gate("BB", self.c["BB"], answers(nationalities=["ZZ"], **a))[0])

    def test_gate_retirement_needs_age(self):
        a = answers(income_source="retired_passive", monthly_income_usd=2000, age_band="30_44", savings_usd=0)
        self.assertFalse(residence_gate("BB", self.c["BB"], a)[0])

    def test_gate_investor_by_savings(self):
        a = answers(income_source="job_seeker", monthly_income_usd=0, savings_usd=300000)
        self.assertTrue(residence_gate("BB", self.c["BB"], a)[0])

    def test_gate_missing_routes_flags(self):
        self.assertEqual(residence_gate("DD", self.c["DD"], answers()), (True, ["unknown-route"]))

    def test_gate_spouse_passport_passes_as_family_route(self):
        a = answers(income_source="remote_job", monthly_income_usd=0, family="married", spouse_nationalities=["AA"])
        self.assertEqual(residence_gate("AA", self.c["AA"], a), (True, ["family-route"]))


class ResidenceGateThresholdTest(unittest.TestCase):
    def gate(self, kind, thresholds, **kw):
        route = dict(type=kind, **thresholds)
        return residence_gate("AA", country(residence_routes=[route]), answers(**kw))

    def test_nomad_funds_only_savings_below_fails(self):
        self.assertEqual(self.gate("digital_nomad", {"min_funds_usd": 20000}, savings_usd=10000), (False, []))

    def test_nomad_funds_only_band_reaching_minimum_is_near(self):
        result = self.gate("digital_nomad", {"min_funds_usd": 20000}, savings_usd=10000, savings_band_max=50000)
        self.assertEqual(result, (True, ["near-threshold:digital_nomad"]))

    def test_nomad_funds_only_savings_above_passes(self):
        self.assertEqual(self.gate("digital_nomad", {"min_funds_usd": 20000}, savings_usd=25000), (True, []))

    def test_self_employed_investment_above_savings_fails(self):
        result = self.gate(
            "self_employed", {"min_investment_usd": 50000}, income_source="freelance_business", savings_usd=10000
        )
        self.assertEqual(result, (False, []))

    def test_passive_income_met_but_investment_not_fails(self):
        result = self.gate(
            "passive_income",
            {"min_income_usd_month": 2000, "min_investment_usd": 200000},
            income_source="retired_passive",
            monthly_income_usd=3000,
            savings_usd=10000,
        )
        self.assertEqual(result, (False, []))

    def test_investor_investment_met_but_income_not_fails(self):
        result = self.gate(
            "investor",
            {"min_investment_usd": 100000, "min_income_usd_month": 5000},
            monthly_income_usd=3000,
            savings_usd=150000,
        )
        self.assertEqual(result, (False, []))

    def test_investor_investment_met_but_funds_not_fails(self):
        result = self.gate(
            "investor", {"min_investment_usd": 100000, "min_funds_usd": 200000}, savings_usd=150000
        )
        self.assertEqual(result, (False, []))

    def test_all_three_met_passes_without_adding_funds_to_investment(self):
        thresholds = {"min_income_usd_month": 2000, "min_funds_usd": 100000, "min_investment_usd": 100000}
        self.assertEqual(self.gate("investor", thresholds, savings_usd=100000), (True, []))


class FreeMovementTest(unittest.TestCase):
    def setUp(self):
        self.table = free_movement()
        self.ctx = context(agreements=self.table)

    def gate(self, code, **kw):
        a = answers(monthly_income_usd=0, savings_usd=0, **kw)
        return residence_gate(code, country(residence_routes=[]), a, self.table)

    def test_own_passport_in_the_agreement_passes(self):
        self.assertEqual(self.gate("BB", nationalities=["AA"]), (True, ["free-movement"]))

    def test_spouse_passport_in_the_agreement_is_a_family_route(self):
        self.assertEqual(self.gate("BB", spouse_nationalities=["AA"]), (True, ["family-route"]))

    def test_passport_outside_the_agreement_fails(self):
        self.assertEqual(self.gate("BB", nationalities=["ZZ"]), (False, []))

    def test_destination_outside_the_agreement_fails(self):
        self.assertEqual(self.gate("DD", nationalities=["AA"]), (False, []))

    def test_one_way_agreement_works_in_its_direction_only(self):
        self.assertEqual(self.gate("BB", nationalities=["CC"]), (True, ["free-movement"]))
        self.assertEqual(self.gate("CC", nationalities=["BB"]), (False, []))

    def test_any_of_two_passports_is_enough(self):
        self.assertEqual(self.gate("BB", nationalities=["ZZ", "AA"]), (True, ["free-movement"]))

    def test_own_country_and_short_visits_get_no_flag(self):
        self.assertEqual(self.gate("BB", nationalities=["AA", "BB"]), (True, []))
        self.assertEqual(self.gate("BB", nationalities=["AA"], stay="short_visits"), (True, []))

    def test_no_table_means_no_right(self):
        a = answers(nationalities=["AA"], monthly_income_usd=0, savings_usd=0)
        self.assertEqual(residence_gate("BB", country(residence_routes=[]), a), (False, []))

    def test_residence_and_jobs_musts_do_not_remove(self):
        c = country(pr_path=False, foreign_job_openness=0)
        for key in ("residence", "jobs"):
            self.assertIsNone(must_fail(key, "BB", c, answers(nationalities=["AA"]), self.ctx), key)
            self.assertIsNotNone(must_fail(key, "BB", c, answers(nationalities=["ZZ"]), self.ctx), key)
            spouse = answers(nationalities=["ZZ"], spouse_nationalities=["AA"])
            self.assertIsNotNone(must_fail(key, "BB", c, spouse, self.ctx), key)

    def test_other_musts_still_remove(self):
        c = country(cost_single_usd=9000)
        self.assertIsNotNone(must_fail("cost", "BB", c, answers(nationalities=["AA"]), self.ctx))


class UnknownMinimumTest(unittest.TestCase):
    def gate(self, *routes, **kw):
        return residence_gate("AA", country(residence_routes=[dict(r) for r in routes]), answers(**kw))

    def test_each_money_checked_type_without_a_minimum_is_flagged(self):
        for kind, src in (("digital_nomad", "remote_job"), ("self_employed", "freelance_business"),
                          ("retirement", "retired_passive"), ("passive_income", "retired_passive"),
                          ("investor", "job_seeker")):
            self.assertEqual(self.gate({"type": kind}, income_source=src), (True, [f"unknown-minimum:{kind}"]), kind)

    def test_types_without_a_money_check_get_no_flag(self):
        self.assertEqual(self.gate({"type": "work_permit"}, income_source="job_seeker"), (True, []))

    def test_a_study_route_with_no_amount_on_file_says_so(self):
        flags = self.gate({"type": "study"}, income_source="student")
        self.assertEqual(flags, (True, ["unknown-minimum:study"]))

    def test_unknown_minimum_still_needs_the_income_source_and_age(self):
        self.assertEqual(self.gate({"type": "digital_nomad"}, income_source="retired_passive"), (False, []))
        old = {"type": "retirement", "min_age": 60}
        self.assertEqual(self.gate(old, income_source="retired_passive", age_band="30_44"), (False, []))

    def test_clean_route_wins_whatever_the_order(self):
        unknown, clean = {"type": "investor"}, {"type": "digital_nomad", "min_income_usd_month": 1000}
        self.assertEqual(self.gate(unknown, clean), (True, []))
        self.assertEqual(self.gate(clean, unknown), (True, []))

    def test_near_and_unknown_both_show(self):
        near = {"type": "digital_nomad", "min_income_usd_month": 4000}
        result = self.gate({"type": "investor"}, near, income_band_max=5000)
        self.assertEqual(result, (True, ["near-threshold:digital_nomad", "unknown-minimum:investor"]))

    def test_a_minimum_of_zero_is_known(self):
        self.assertEqual(self.gate({"type": "investor", "min_investment_usd": 0}), (True, []))


class RouteFundsTest(unittest.TestCase):
    STUDY = {"type": "study", "min_funds_usd": 12725}
    SEEKER = {"type": "job_seeker", "min_funds_usd": 8000}
    WORK = {"type": "work_permit"}

    def gate(self, *routes, **kw):
        a = answers(**{"income_source": "student", "need_local_job": "yes", "savings_usd": 6000, **kw})
        return residence_gate("AA", country(residence_routes=[dict(r) for r in routes]), a)

    def test_a_work_permit_does_not_silence_the_study_money(self):
        for work in (self.WORK, dict(self.WORK, min_funds_usd=100)):
            self.assertEqual(self.gate(self.STUDY, work), (True, ["route-funds:study:12725"]))

    def test_the_smallest_amount_of_their_own_type_is_named(self):
        cheaper = {"type": "study", "min_funds_usd": 9000.0}
        self.assertEqual(self.gate(self.STUDY, cheaper, self.SEEKER), (True, ["route-funds:study:9000"]))

    def test_a_job_seeker_sees_the_job_seeker_money(self):
        result = self.gate(self.STUDY, self.SEEKER, self.WORK, income_source="job_seeker")
        self.assertEqual(result, (True, ["route-funds:job_seeker:8000"]))

    def test_no_flag_for_other_income_sources(self):
        for source in ("remote_job", "freelance_business", "retired_passive"):
            self.assertNotIn("route-funds", str(self.gate(self.STUDY, self.SEEKER, self.WORK,
                                                          income_source=source)), source)

    def test_no_flag_when_their_type_does_not_fit(self):
        self.assertEqual(self.gate(self.SEEKER, self.WORK), (True, []))

    def test_one_unknown_amount_of_their_type_is_said_as_unknown(self):
        self.assertEqual(self.gate(self.STUDY, {"type": "study"}), (True, ["unknown-minimum:study"]))

    def test_no_flag_when_the_money_is_within_reach(self):
        self.assertEqual(self.gate(self.STUDY, savings_usd=12725), (True, []))
        self.assertEqual(self.gate(self.STUDY, savings_band_max=12725), (True, []))
        self.assertEqual(self.gate(self.STUDY, {"type": "study", "min_funds_usd": 5000}), (True, []))
        self.assertEqual(self.gate(self.STUDY, savings_band_max=10000), (True, ["route-funds:study:12725"]))

    def test_a_money_route_they_meet_silences_it(self):
        investor = {"type": "investor", "min_investment_usd": 5000}
        self.assertEqual(self.gate(self.STUDY, investor), (True, []))
        self.assertEqual(self.gate(self.STUDY, investor, savings_usd=1000, savings_band_max=5000), (True, []))

    def test_a_money_route_they_miss_or_with_unknown_money_does_not(self):
        for investor in ({"type": "investor", "min_investment_usd": 250000}, {"type": "investor"}):
            self.assertEqual(self.gate(self.STUDY, investor), (True, ["route-funds:study:12725"]))

    def test_no_flag_when_no_route_had_to_fit(self):
        self.assertEqual(self.gate(self.STUDY, nationalities=["AA"]), (True, []))
        self.assertEqual(self.gate(self.STUDY, spouse_nationalities=["AA"]), (True, ["family-route"]))
        self.assertEqual(self.gate(self.STUDY, stay="short_visits"), (True, []))


class RouteNoPrTest(unittest.TestCase):
    NOMAD = {"type": "digital_nomad", "min_income_usd_month": 1000}

    def no_pr(self, *routes, code="AA", agreements=(), **kw):
        return route_no_pr(code, country(residence_routes=list(routes)), answers(**kw), agreements)

    def test_fitting_route_decides(self):
        self.assertTrue(self.no_pr(dict(self.NOMAD, leads_to_pr=False)))
        self.assertFalse(self.no_pr(dict(self.NOMAD, leads_to_pr=True)))

    def test_route_that_does_not_fit_does_not_count(self):
        work = {"type": "work_permit", "leads_to_pr": True}
        self.assertTrue(self.no_pr(dict(self.NOMAD, leads_to_pr=False), work))

    def test_near_route_and_unknown_minimum_both_count(self):
        near = {"type": "digital_nomad", "min_income_usd_month": 4000, "leads_to_pr": True}
        self.assertFalse(self.no_pr(near, income_band_max=5000))
        self.assertFalse(self.no_pr({"type": "digital_nomad", "leads_to_pr": True}))
        self.assertTrue(self.no_pr({"type": "digital_nomad", "leads_to_pr": False}))

    def test_not_when_the_gate_did_not_need_a_route(self):
        route = dict(self.NOMAD, leads_to_pr=False)
        self.assertFalse(self.no_pr(route, nationalities=["AA"]))
        self.assertFalse(self.no_pr(route, spouse_nationalities=["AA"]))
        self.assertFalse(self.no_pr(route, stay="short_visits"))
        self.assertFalse(self.no_pr(route, code="BB", nationalities=["AA"], agreements=free_movement()))
        self.assertFalse(route_no_pr("DD", country(), answers()))


class InvestTest(unittest.TestCase):
    """`invest` is yes, no, or left out for "only if nothing else fits" and for people who are not asked."""

    KNOWN = {"type": "investor", "min_investment_usd": 5000, "leads_to_pr": True}
    UNKNOWN = {"type": "investor", "leads_to_pr": True}
    NOMAD = {"type": "digital_nomad", "min_income_usd_month": 1000, "leads_to_pr": True}

    def there(self, *routes):
        return country(residence_routes=list(routes))

    def test_no_takes_the_investor_route_out(self):
        for route in (self.KNOWN, self.UNKNOWN):
            self.assertEqual(residence_gate("AA", self.there(route), answers(invest="no")), (False, []))
            self.assertTrue(residence_gate("AA", self.there(route), answers())[0])
            self.assertTrue(residence_gate("AA", self.there(route), answers(invest="yes"))[0])
        both = self.there(self.KNOWN, self.NOMAD)
        self.assertEqual(ways_in("AA", both, answers(invest="no")), ["remote worker (1,000 USD a month)"])

    def test_an_unknown_amount_leads_to_residence_only_after_a_yes(self):
        there = self.there(self.UNKNOWN)
        self.assertTrue(route_no_pr("AA", there, answers()))
        self.assertFalse(route_no_pr("AA", there, answers(invest="yes")))
        self.assertFalse(route_no_pr("AA", self.there(self.KNOWN), answers()))
        self.assertFalse(route_no_pr("AA", self.there(self.UNKNOWN, self.NOMAD), answers()))

    def test_investing_does_not_bring_residence_when_another_way_in_fits(self):
        """"Only if nothing else fits": the remote worker visa fits, so its end decides."""
        dead_end = dict(self.NOMAD, leads_to_pr=False)
        there = self.there(self.KNOWN, dead_end)
        self.assertTrue(route_no_pr("AA", there, answers()))
        self.assertFalse(route_no_pr("AA", there, answers(invest="yes")))
        self.assertTrue(route_no_pr("AA", there, answers(invest="no")))

    def test_investor_only_when_nothing_else_fits_and_they_did_not_say_yes(self):
        only = self.there(self.KNOWN, {"type": "retirement", "leads_to_pr": True})
        self.assertTrue(investor_only("AA", only, answers()))
        self.assertFalse(investor_only("AA", only, answers(invest="yes")))
        self.assertFalse(investor_only("AA", only, answers(invest="no")))
        self.assertFalse(investor_only("AA", self.there(self.KNOWN, self.NOMAD), answers()))

    def test_another_way_in_that_may_fit_is_shown_next_to_investing(self):
        """A row that names only "investor (5,000 USD)" would hide that a remote worker route may fit too."""
        there = self.there(self.KNOWN, {"type": "digital_nomad", "leads_to_pr": True})
        self.assertEqual(ways_in("AA", there, answers()), ["investor (5,000 USD)", "remote worker (amount unknown)"])
        self.assertEqual(residence_gate("AA", there, answers()), (True, ["unknown-minimum:digital_nomad"]))
        self.assertEqual(ways_in("AA", there, answers(invest="yes")), ["investor (5,000 USD)"])
        self.assertEqual(residence_gate("AA", there, answers(invest="yes")), (True, []))
        self.assertEqual(residence_gate("AA", self.there(self.KNOWN), answers()), (True, []))

    def test_not_investor_only_when_no_route_had_to_fit(self):
        there = self.there(self.KNOWN)
        self.assertFalse(investor_only("AA", there, answers(nationalities=["AA"])))
        self.assertFalse(investor_only("AA", there, answers(spouse_nationalities=["AA"])))
        self.assertFalse(investor_only("AA", there, answers(stay="short_visits")))
        self.assertFalse(investor_only("BB", there, answers(nationalities=["AA"]), free_movement()))
        self.assertFalse(investor_only("AA", country(), answers()))


class ExclusionsTest(unittest.TestCase):
    def test_proposed_exclusions(self):
        excluded = proposed_exclusions(context().countries)
        self.assertEqual([c for c, _ in excluded], ["CC"])
        self.assertIn("war", excluded[0][1])

    def test_collapsed_services_proposed(self):
        countries = context().countries
        countries["BB"]["facts"]["collapsed_services"] = {"value": True, "date": "2026-02", "source": "test", "tier": "A"}
        self.assertIn(("BB", "state services have collapsed"), proposed_exclusions(countries))

    def test_war_reason_wins_over_collapsed_services(self):
        countries = context().countries
        countries["CC"]["facts"]["collapsed_services"] = {"value": True, "date": "2026-02", "source": "test", "tier": "A"}
        self.assertIn(("CC", "active war"), proposed_exclusions(countries))
        self.assertNotIn(("CC", "state services have collapsed"), proposed_exclusions(countries))


class QualityFloorTest(unittest.TestCase):
    def test_floor_needs_three_of_four_below_the_limit(self):
        low = country(political_stability_pct=50, wgi_rule_of_law=40, healthcare_index=5.0, utilities_index=9)
        self.assertEqual(
            quality_floor(low),
            "lowest fifth of the world on political stability 50 (limit 53.1), rule of law 40 (limit 41.3), "
            "healthcare coverage 5 (limit 5.2)",
        )
        two = country(political_stability_pct=50, wgi_rule_of_law=40, healthcare_index=6, utilities_index=9)
        self.assertIsNone(quality_floor(two))

    def test_floor_ignores_missing_numbers_and_the_limit_itself(self):
        self.assertIsNone(quality_floor(country(political_stability_pct=50, wgi_rule_of_law=40)))
        edge = country(political_stability_pct=50, wgi_rule_of_law=40, healthcare_index=5.2)
        self.assertIsNone(quality_floor(edge))
        unrated = country(political_stability_pct=50, wgi_rule_of_law=None, healthcare_index=5.0)
        self.assertIsNone(quality_floor(unrated))

    def test_floor_is_proposed_after_the_other_reasons(self):
        low = dict(political_stability_pct=10, wgi_rule_of_law=10, healthcare_index=1)
        countries = {"AA": country(**low), "BB": country(conflict_risk="active_war", **low)}
        out = dict(proposed_exclusions(countries))
        self.assertTrue(out["AA"].startswith("lowest fifth"))
        self.assertEqual(out["BB"], "active war")


if __name__ == "__main__":
    unittest.main()
