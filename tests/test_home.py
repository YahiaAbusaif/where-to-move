import unittest
from unittest import mock

from tests.scoring_helpers import TODAY, answers, country
from wtm import home, knockouts
from wtm.constants import CATEGORY_KEYS
from wtm.rank import rank
from wtm.scoring import make_context


def basics(law=50, homicide=3.0, health=6.0, cost=1000, climate=("mild",)):
    return country(
        cpi=law, wgi_rule_of_law=law, equal_law_index=law / 100, voice_score=law,
        homicide_rate=homicide, conflict_risk="none", political_stability_pct=60,
        healthcare_index=health, schools_index=6, utilities_index=6, transport_index=6,
        cost_single_usd=cost, climate=list(climate),
    )


def context(**countries):
    return make_context(countries, {}, {}, TODAY)


def world():
    """Three countries with the best scores, so that the world's top fifth is out of reach for the others."""
    best = basics(law=95, homicide=0.5, health=9)
    for key in ("schools_index", "utilities_index"):
        best["facts"][key]["value"] = 9.8
    return {code: best for code in ("X1", "X2", "X3")}


def fail(rate, mode, ref=0.6):
    here = country() if ref is None else country(homicide_rate=ref)
    a = answers(safety_limit=mode)
    return home.homicide_fail(country(homicide_rate=rate), a, context(AA=here))


class ReferenceTest(unittest.TestCase):
    def test_reference_defaults_to_the_current_country(self):
        self.assertEqual(home.reference_code(answers()), "AA")
        self.assertEqual(home.reference_code(answers(reference_country=None)), "AA")
        self.assertEqual(home.reference_code(answers(reference_country="BB")), "BB")

    def test_reference_outside_the_data_is_none(self):
        self.assertIsNone(home.reference(answers(), context()))


class SafetyLimitTest(unittest.TestCase):
    def test_limits_follow_the_home_country(self):
        self.assertIsNone(fail(1.1, "same"))
        self.assertIsNotNone(fail(1.2, "same"))
        self.assertIsNotNone(fail(0.6, "safer"))
        self.assertIsNone(fail(0.5, "safer"))
        self.assertIsNone(fail(1.6, "less_ok"))
        self.assertIsNotNone(fail(1.7, "less_ok"))

    def test_limits_grow_with_a_high_home_rate(self):
        self.assertIsNone(fail(12.5, "same", ref=10))
        self.assertIsNotNone(fail(12.6, "same", ref=10))
        self.assertIsNone(fail(20, "less_ok", ref=10))
        self.assertIsNotNone(fail(20.1, "less_ok", ref=10))

    def test_fixed_is_the_default_and_ignores_the_home_country(self):
        self.assertIsNone(fail(7.9, "fixed", ref=0.6))
        self.assertIsNotNone(fail(8, "fixed", ref=30))
        here = context(AA=country(homicide_rate=0.6))
        self.assertIsNone(home.homicide_fail(country(homicide_rate=7.9), answers(), here))

    def test_no_reference_figure_falls_back_to_eight(self):
        for mode in ("safer", "same", "less_ok"):
            self.assertIsNone(fail(7.9, mode, ref=None))
            self.assertIsNotNone(fail(8, mode, ref=None))
        a = answers(safety_limit="same")
        self.assertIsNone(home.homicide_fail(country(homicide_rate=7.9), a, context()))

    def test_no_figure_for_the_country_never_fails(self):
        self.assertIsNone(home.homicide_fail(country(), answers(safety_limit="safer"),
                                             context(AA=country(homicide_rate=0.6))))

    def test_reason_gives_both_numbers(self):
        self.assertEqual(fail(4, "same", ref=1.3), "4 homicides per 100,000, where you live has 1.3")
        self.assertEqual(fail(8, "fixed"), "homicide rate 8 per 100,000 is 8 or more")

    def test_reason_names_a_reference_they_do_not_live_in(self):
        a = answers(safety_limit="same", reference_country="BB")
        ctx = context(BB=country(homicide_rate=1.3))
        self.assertEqual(home.homicide_fail(country(homicide_rate=4), a, ctx),
                         "4 homicides per 100,000, Testland has 1.3")

    def test_active_war_always_fails(self):
        ctx = context(AA=country(homicide_rate=30))
        war = country(homicide_rate=1, conflict_risk="active_war")
        for mode in ("safer", "same", "less_ok", "fixed"):
            self.assertEqual(knockouts.must_fail("safety", "BB", war, answers(safety_limit=mode), ctx),
                             "active war")

    def test_safety_must_uses_the_home_limit(self):
        ctx = context(AA=country(homicide_rate=0.6))
        there = country(homicide_rate=4)
        self.assertIsNone(knockouts.must_fail("safety", "BB", there, answers(), ctx))
        self.assertIn("where you live has 0.6",
                      knockouts.must_fail("safety", "BB", there, answers(safety_limit="same"), ctx))


class HomeFlagsTest(unittest.TestCase):
    def flags(self, there, here=None, scores=None, **overrides):
        ctx = context(AA=basics() if here is None else here, BB=there, **world())
        return home.home_flags("BB", there, scores or {}, answers(**overrides), ctx)

    def test_not_above_home(self):
        self.assertEqual(self.flags(basics()), ["not-above-home"])
        self.assertEqual(self.flags(basics(law=10, homicide=30, health=2)), ["not-above-home"])

    def test_one_better_basic_clears_not_above_home(self):
        for better in (basics(law=90), basics(homicide=0.5), basics(health=9)):
            self.assertEqual(self.flags(better), [])

    def test_no_climate_flag_when_home_already_has_the_full_score(self):
        warm = basics(climate=("warm_hot",))
        flags = self.flags(warm, here=warm, why_move=["climate"], climate=["warm_hot"])
        self.assertEqual([f for f in flags if f.startswith("no-gain:")], [])

    def test_no_no_gain_flag_in_the_top_fifth_of_the_world(self):
        """Healthcare 82 of 100 is where the top fifth starts, so 82 against 88 at home is no reason to say no."""
        here = basics(health=8.8)
        self.assertNotIn("no-gain:health", self.flags(basics(health=8.2), here=here, why_move=["health"]))
        self.assertIn("no-gain:health", self.flags(basics(health=8.1), here=here, why_move=["health"]))

    def test_no_gain_on_services_compares_power_water_and_internet(self):
        there = basics(law=90, health=9)
        there["facts"]["schools_index"]["value"] = 9
        self.assertIn("no-gain:services", self.flags(there, why_move=["services"]))
        there["facts"]["utilities_index"]["value"] = 6.1
        there["facts"]["healthcare_index"]["value"] = 1
        self.assertNotIn("no-gain:services", self.flags(there, why_move=["services"]))

    def test_no_gain_per_reason(self):
        why = ["climate", "cost", "services", "rule_of_law"]
        cold = basics(climate=("cold",))
        same = self.flags(cold, here=cold, why_move=why, climate=["mild"])
        self.assertEqual(same, ["not-above-home"] + [f"no-gain:{r}" for r in why])
        better = basics(law=90, health=9, cost=999)
        better["facts"]["utilities_index"]["value"] = 7
        self.assertEqual(self.flags(better, here=basics(climate=("cold",)), why_move=why, climate=["mild"]), [])

    def test_no_gain_on_safety_compares_the_score(self):
        self.assertIn("no-gain:safety", self.flags(basics(), why_move=["safety"]))
        self.assertNotIn("no-gain:safety", self.flags(basics(homicide=0.5), why_move=["safety"]))

    def test_no_gain_on_health_and_schools_compares_the_fact(self):
        why = ["health", "schools"]
        here = basics(health=6)
        self.assertEqual(self.flags(basics(law=90, health=6), here=here, why_move=why),
                         ["no-gain:health", "no-gain:schools"])
        better = basics(law=90, health=7)
        better["facts"]["schools_index"]["value"] = 7
        self.assertEqual(self.flags(better, here=here, why_move=why), [])
        self.assertEqual(self.flags(country(), here=here, why_move=why), [])
        self.assertEqual(self.flags(basics(law=90), here=country(), why_move=why), [])

    def test_jobs_writes_no_flag(self):
        self.assertEqual(self.flags(basics(law=90), why_move=["jobs"]), [])

    def test_no_reason_no_gain_flag(self):
        self.assertEqual(self.flags(basics(law=90)), [])

    def test_no_climate_wish_no_climate_flag(self):
        self.assertNotIn("no-gain:climate", self.flags(basics(), why_move=["climate"]))

    def test_verified_score_replaces_the_computed_one(self):
        self.assertEqual(self.flags(basics(), scores={"safety": 10.0}), [])

    def test_reference_without_numbers_writes_no_flag(self):
        why = ["climate", "cost", "services", "rule_of_law"]
        self.assertEqual(self.flags(basics(), here=country(), why_move=why, climate=["mild"]), [])
        self.assertEqual(self.flags(basics(), here={"name": "Bare"}, why_move=why), [])
        ctx = context(BB=basics())
        self.assertEqual(home.home_flags("BB", basics(), {}, answers(why_move=why), ctx), [])

    def test_country_without_numbers_writes_no_flag(self):
        self.assertEqual(self.flags(country(), why_move=["cost", "services", "rule_of_law"]), [])

    def test_reference_is_not_flagged_against_itself(self):
        ctx = context(AA=basics())
        self.assertEqual(home.home_flags("AA", basics(), {}, answers(why_move=["cost"]), ctx), [])


class RankHomeTest(unittest.TestCase):
    def run_rank(self, verified=None, **overrides):
        ctx = context(AA=basics(), BB=basics(), CC=basics(law=90))
        a = answers(importance={k: "nice" for k in CATEGORY_KEYS}, stay="short_visits", **overrides)
        result = rank(a, {"cost": 100}, ctx, verified=verified)
        return {r.code: r.flags for r in result.ranked}

    def test_rows_carry_the_flags_also_for_unweighted_basics(self):
        flags = self.run_rank()
        self.assertIn("not-above-home", flags["BB"])
        self.assertNotIn("not-above-home", flags["CC"])

    def test_kept_country_is_flagged_too(self):
        self.assertIn("not-above-home", self.run_rank(kept_countries=["BB"])["BB"])

    def test_verified_scores_of_the_reference_count(self):
        verified = {"AA": {"safety": 1.0}}
        self.assertNotIn("not-above-home", self.run_rank(verified=verified)["BB"])

    def test_reference_country_in_the_ranking_is_not_flagged(self):
        flags = self.run_rank(reference_country="BB")
        self.assertNotIn("not-above-home", flags["BB"])

    def test_home_numbers_are_computed_once(self):
        with mock.patch("wtm.rank.home_numbers", wraps=home.home_numbers) as spy:
            self.run_rank()
        spy.assert_called_once()



class NoBetterThanHomeTest(unittest.TestCase):
    """A country that is no better on more than half of the reasons for leaving is left out."""

    WHY = ["schools", "health", "rule_of_law"]

    def result(self, there, here=None, verified=None, others=(), **overrides):
        ctx = context(AA=dict(basics(), name="Homeland") if here is None else here, BB=there, **world(), **dict(others))
        overrides.setdefault("why_move", self.WHY)
        a = answers(importance={k: "nice" for k in CATEGORY_KEYS}, stay="short_visits", **overrides)
        return rank(a, {"cost": 100}, ctx, verified=verified)

    def left_out(self, result):
        return {r.code: r.reason for r in result.removed if r.code == "BB"}

    def worse(self, **changes):
        there = basics(law=90, health=4.6)
        there["facts"]["schools_index"]["value"] = 2.4
        for key, value in changes.items():
            there["facts"][key]["value"] = value
        return there

    def test_two_of_three_leaves_it_out_with_the_numbers(self):
        result = self.result(self.worse())
        self.assertEqual(self.left_out(result)["BB"],
                         "no better than Homeland on most of what you are leaving for: "
                         "schools 2.4 against 6, healthcare 46 against 60")
        self.assertEqual(result.knockout_counts["not_better_than_home"], 1)

    def test_one_of_three_stays_with_the_flags(self):
        result = self.result(self.worse(healthcare_index=9))
        self.assertEqual(self.left_out(result), {})
        self.assertIn("no-gain:schools", [r for r in result.ranked if r.code == "BB"][0].flags)

    def test_one_of_two_stays_and_one_of_one_does_not(self):
        there = self.worse()
        self.assertEqual(self.left_out(self.result(there, why_move=["schools", "rule_of_law"])), {})
        self.assertIn("BB", self.left_out(self.result(there, why_move=["schools"])))

    def test_cost_jobs_and_climate_do_not_count(self):
        self.assertEqual(self.left_out(self.result(basics(cost=9999), why_move=["cost", "jobs", "climate"])), {})

    def test_a_high_number_at_home_counts_and_the_top_fifth_stays(self):
        here = basics()
        here["facts"]["schools_index"]["value"] = 10
        self.assertIn("schools 6 against 10",
                      self.left_out(self.result(basics(), here=here, why_move=["schools"]))["BB"])
        top = basics()
        top["facts"]["schools_index"]["value"] = 6.4
        self.assertEqual(self.left_out(self.result(top, here=here, why_move=["schools"])), {})

    def test_the_top_fifth_of_a_score_is_taken_over_all_countries(self):
        """Both have the best safety score there is, so nobody is told that it is no better than home."""
        best = basics(homicide=0.5)
        self.assertEqual(self.left_out(self.result(best, here=best, why_move=["safety"])), {})
        self.assertIn("BB", self.left_out(self.result(basics(), here=best, why_move=["safety"])))

    def test_services_compare_power_water_and_internet_only(self):
        there = basics(law=90, health=10)
        there["facts"]["utilities_index"]["value"] = 5.5
        self.assertIn("power, water and internet 55 against 60",
                      self.left_out(self.result(there, why_move=["services"]))["BB"])
        there = basics(health=1)
        there["facts"]["utilities_index"]["value"] = 6.1
        self.assertEqual(self.left_out(self.result(there, why_move=["services"])), {})

    def test_a_kept_automatic_exclusion_skips_the_rule(self):
        kept = self.result(self.worse(), auto_exclusions_kept=["BB"])
        self.assertEqual(self.left_out(kept), {})
        self.assertIn("BB", [r.code for r in kept.ranked])

    def test_a_short_list_names_the_reason_that_brings_most_back(self):
        """Seven countries are no better on healthcare, one of them on schools too."""
        def there(schools, health):
            c = basics(health=health)
            c["facts"]["schools_index"]["value"] = schools
            return c
        others = {f"H{i}": there(7, 5) for i in range(6)}
        result = self.result(there(5, 5), others=others, why_move=["health"])
        self.assertEqual(len(result.ranked), 3)
        self.assertEqual(result.home_rule, {"left_out": 7, "reason": "health", "listed": 10})
        both = self.result(there(5, 5), others=others, why_move=["schools", "health"])
        self.assertEqual(both.knockout_counts["not_better_than_home"], 1)
        self.assertEqual(both.home_rule["listed"], 9)

    def test_a_short_list_that_no_single_reason_makes_longer_names_none(self):
        there = basics(law=10, health=5)
        there["facts"]["schools_index"]["value"] = 5
        result = self.result(there, why_move=self.WHY)
        self.assertEqual(result.home_rule, {"left_out": 1, "reason": None, "listed": 3})

    def test_no_word_on_the_rule_for_a_list_of_ten_or_when_it_removed_nothing(self):
        self.assertIsNone(self.result(basics(law=90), why_move=["rule_of_law"]).home_rule)
        others = {f"H{i}": basics(health=9) for i in range(7)}
        long = self.result(self.worse(), others=others, why_move=["health"])
        self.assertEqual(len(long.ranked), 10)
        self.assertIsNone(long.home_rule)

    def test_a_missing_number_does_not_count(self):
        there = self.worse()
        del there["facts"]["schools_index"]
        there["facts"]["healthcare_index"]["value"] = 9
        self.assertEqual(self.left_out(self.result(there, why_move=["schools", "health"])), {})

    def test_verified_scores_count(self):
        verified = {"BB": {"safety": 1.0}}
        self.assertEqual(self.left_out(self.result(basics(homicide=0.5), why_move=["safety"])), {})
        self.assertIn("safety score 1 against", self.left_out(
            self.result(basics(homicide=0.5), verified=verified, why_move=["safety"]))["BB"])

    def test_kept_by_the_person(self):
        self.assertEqual(self.left_out(self.result(self.worse(), kept_countries=["BB"])), {})

    def test_no_home_in_the_data(self):
        self.assertEqual(self.left_out(self.result(self.worse(), current_country="ZZ")), {})


if __name__ == "__main__":
    unittest.main()
