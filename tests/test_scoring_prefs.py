import unittest

from tests.scoring_helpers import answers, context, country
from wtm.scoring import entry_for, score_category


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


if __name__ == "__main__":
    unittest.main()
