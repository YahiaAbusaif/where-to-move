import unittest

from tests.scoring_helpers import answers, context, country, free_movement
from wtm.scoring import entry_for, score_category, visit_state


def sc(key, c=None, code="AA", **kw):
    ctx = context()
    if c is None:
        c = ctx.countries.get(code, country())
    return score_category(key, code, c, answers(**kw), ctx)


class PreferenceScoringTest(unittest.TestCase):
    def test_entry_own_passport_is_10(self):
        self.assertEqual(sc("entry", code="BB", nationalities=["BB"]), 10)
        self.assertEqual(entry_for("BB", answers(nationalities=["BB"]), context()), "own")

    def test_entry_e_visa_is_7(self):
        self.assertEqual(sc("entry", code="BB", nationalities=["AA"]), 7)

    def test_entry_missing_pair_is_none(self):
        self.assertIsNone(sc("entry", code="CC", nationalities=["ZZ"]))

    def test_culture_primary_and_secondary(self):
        c = country(culture_regions=["caucasus_central_asian", "eastern_european"])
        self.assertEqual(sc("culture", c, cultures=["eastern_european"]), 6)
        self.assertEqual(sc("culture", c, cultures=["caucasus_central_asian"]), 10)
        self.assertEqual(sc("culture", c, cultures=["western"]), 0)

    def test_religion_majority(self):
        c = country(religion_shares={"muslim": 0.9}, worship_access={}, religious_restrictions="none")
        self.assertEqual(sc("religion", c, religion="muslim", religion_env="muslim_majority"), 10)

    def test_religion_practise_freely_capped(self):
        c = country(religion_shares={"christian": 0.8}, worship_access={"muslim": "many"}, religious_restrictions="some")
        self.assertEqual(sc("religion", c, religion="muslim", religion_env="practise_freely"), 6)

    def test_religion_prefer_not_uses_restrictions(self):
        c = country(religion_shares={}, worship_access={}, religious_restrictions="none")
        self.assertEqual(sc("religion", c, religion="prefer_not", religion_env="practise_freely"), 10)

    def restricted_country(self, **facts):
        return country(religion_shares={"muslim": 0.9, "christian": 0.1}, religious_restrictions="high",
                       worship_access={"muslim": "many", "christian": "some"}, **facts)

    def test_own_majority_is_not_capped(self):
        c = self.restricted_country(majority_practice_restricted=False)
        self.assertEqual(sc("religion", c, religion="muslim"), 10)
        self.assertEqual(sc("religion", c, religion="muslim", religion_env="muslim_majority"), 10)
        self.assertEqual(sc("religion", c, religion="christian"), 3)

    def test_restricted_or_unread_majority_stays_capped(self):
        for c in (self.restricted_country(majority_practice_restricted=True), self.restricted_country()):
            self.assertEqual(sc("religion", c, religion="muslim"), 3)
            self.assertEqual(sc("religion", c, religion="muslim", religion_env="muslim_majority"), 3)

    def test_majority_wish_for_another_faith_stays_capped(self):
        c = self.restricted_country(majority_practice_restricted=False)
        self.assertEqual(sc("religion", c, religion="muslim", religion_env="christian_majority"), 2)
        self.assertEqual(sc("religion", c, religion="christian", religion_env="muslim_majority"), 3)

    def test_none_and_other_are_not_a_majority_faith(self):
        for faith in ("none", "other"):
            c = country(religion_shares={faith: 0.9}, worship_access={}, religious_restrictions="high",
                        majority_practice_restricted=False)
            self.assertEqual(sc("religion", c, religion=faith), 3, faith)

    def test_language_speak_mode(self):
        self.assertEqual(sc("language", code="BB", languages=["en"], language={"mode": "speak"}), 8)

    def test_language_target_mode(self):
        self.assertEqual(sc("language", code="BB", language={"mode": "target", "target": "es"}), 6)

    def test_climate_with_nature(self):
        c = country(climate=["mild"], coast=True, mountains=False, forests=True)
        self.assertEqual(sc("climate", c, climate=["mild"], nature=["coast", "mountains"]), 8.5)

    def test_climate_without_nature(self):
        c = country(climate=["mild"], coast=True, mountains=False, forests=True)
        self.assertEqual(sc("climate", c, climate=["mild"]), 10)

    def test_distance_bands(self):
        # AA capital (Cairo coordinates) to BB capital (Lisbon coordinates), about 5.2 hours
        self.assertEqual(sc("distance", code="BB", current_country="AA"), 6)

    def test_distance_unknown_current_country_is_none(self):
        self.assertIsNone(sc("distance", code="BB", current_country="ZZ"))


class VisitLengthTest(unittest.TestCase):
    """Fixture pairs into CC: BB 30 days, GG 90, JJ 14, HH visa on arrival, II e-visa, AA visa required."""

    def state(self, *passports, code="CC", agreements=(), **kw):
        kw = dict({"stay": "short_visits", "visit_days": 60}, **kw)
        return visit_state(code, answers(nationalities=list(passports), **kw), context(agreements=agreements))

    def entry(self, *passports, **kw):
        kw = dict({"stay": "short_visits", "visit_days": 60}, **kw)
        return sc("entry", code="CC", nationalities=list(passports), **kw)

    def test_too_few_days_are_the_state_and_cap_the_score_at_5(self):
        self.assertEqual(self.state("BB"), 30)
        self.assertEqual(self.entry("BB"), 5)

    def test_enough_days_change_nothing(self):
        self.assertIsNone(self.state("GG"))
        self.assertEqual(self.entry("GG"), 10)
        self.assertIsNone(self.state("BB", visit_days=30))

    def test_a_lower_score_is_not_raised(self):
        ctx = context()
        ctx.matrix[("BB", "CC")] = "visa_required"
        a = answers(nationalities=["BB"], stay="short_visits", visit_days=60)
        self.assertEqual(score_category("entry", "CC", country(), a, ctx), 4)

    def test_no_day_count_is_unknown_and_keeps_the_score(self):
        for passport, points in (("HH", 8), ("II", 7)):
            self.assertEqual(self.state(passport), "unknown", passport)
            self.assertEqual(self.entry(passport), points, passport)
        self.assertEqual(self.state("CC", code="BB"), "unknown")

    def test_the_best_passport_counts(self):
        self.assertIsNone(self.state("BB", "GG"))
        self.assertIsNone(self.state("HH", "GG"))
        self.assertEqual(self.state("BB", "HH"), "unknown")
        self.assertEqual(self.state("JJ", "BB"), 30)
        # AA alone may apply for a visa that covers the visit, so the pair may too.
        self.assertIsNone(self.state("AA", "BB"))
        self.assertEqual(self.state("AA", "BB", entry_max="visa_free"), 30)

    def test_nothing_to_check(self):
        self.assertIsNone(self.state("BB", "CC"))
        self.assertIsNone(self.state("BB", stay="over_5y"))
        self.assertIsNone(self.state("BB", visit_days=None))
        self.assertIsNone(self.state("AA"))
        self.assertIsNone(self.state("CC", code="AA"))
        self.assertIsNone(self.state("ZZ"))
        self.assertEqual(self.entry("BB", stay="over_5y"), 10)

    def test_free_movement_clears_it(self):
        self.assertEqual(self.state("AA", code="BB"), "unknown")
        self.assertIsNone(self.state("AA", code="BB", agreements=free_movement()))
        self.assertIsNone(self.state("CC", code="BB", agreements=free_movement()))


if __name__ == "__main__":
    unittest.main()
