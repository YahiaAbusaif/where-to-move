import copy
import datetime
import unittest

from tests import helpers
from wtm import data


class DataTest(unittest.TestCase):
    def setUp(self):
        self.countries = data.load_countries(helpers.FIXTURES / "countries.json")
        self.languages = data.load_languages(helpers.FIXTURES / "languages.json")

    def test_valid_fixture_has_no_problems(self):
        self.assertEqual(data.validate(self.countries, self.languages), [])

    def test_bad_tier_is_reported(self):
        c = copy.deepcopy(self.countries)
        c["AA"]["facts"]["cpi"]["tier"] = "D"
        problems = data.validate(c, self.languages)
        self.assertTrue(any("AA" in p and "tier" in p for p in problems), problems)

    def test_bad_date_is_reported(self):
        c = copy.deepcopy(self.countries)
        c["AA"]["facts"]["cpi"]["date"] = "2026/02"
        self.assertTrue(any("date" in p for p in data.validate(c, self.languages)))

    def test_bad_enum_is_reported(self):
        c = copy.deepcopy(self.countries)
        c["AA"]["facts"]["conflict_risk"]["value"] = "war"
        self.assertTrue(any("conflict_risk" in p for p in data.validate(c, self.languages)))

    def test_unknown_language_code_is_reported(self):
        c = copy.deepcopy(self.countries)
        c["AA"]["facts"]["languages"]["value"].append({"code": "xx", "share": 0.1, "official": False})
        self.assertTrue(any("xx" in p for p in data.validate(c, self.languages)))

    def test_missing_fact_returns_none(self):
        self.assertIsNone(data.fact(self.countries["DD"], "cpi"))

    def test_fact_reads_value_and_date(self):
        self.assertEqual(data.fact(self.countries["BB"], "cpi"), 57)
        self.assertEqual(data.fact_date(self.countries["BB"], "cpi"), "2025-07")

    def test_stale_after_18_months(self):
        today = datetime.date(2026, 12, 21)
        self.assertEqual(data.months_between("2025-06", today), 18)
        stale = data.stale_facts(self.countries, today)
        self.assertIn(("AA", "homicide_rate", "2025-05"), stale)
        self.assertNotIn(("BB", "cpi", "2025-07"), stale)

    def test_non_ascii_name_round_trips(self):
        self.assertEqual(self.countries["DD"]["name"], "Côte Test")

    def test_write_text_is_utf8(self):
        import tempfile, pathlib

        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "sub" / "x.md"
            data.write_text(p, "Côte d'Ivoire")
            self.assertEqual(p.read_text(encoding="utf-8"), "Côte d'Ivoire")


if __name__ == "__main__":
    unittest.main()
