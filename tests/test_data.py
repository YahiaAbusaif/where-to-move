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

    def test_data_year_must_be_int(self):
        c = copy.deepcopy(self.countries)
        c["AA"]["facts"]["cpi"]["data_year"] = "2025"
        self.assertTrue(any("data_year" in p for p in data.validate(c, self.languages)))

    def test_old_facts(self):
        old = data.old_facts(self.countries, datetime.date(2026, 12, 22))
        self.assertIn(("AA", "homicide_rate", 2019), old)
        self.assertFalse(any(k == "cpi" for _, k, _ in old))

    def test_bad_iso3_is_reported(self):
        c = copy.deepcopy(self.countries)
        c["AA"]["iso3"] = "PRTX"
        self.assertTrue(any("iso3" in p for p in data.validate(c, self.languages)))

    def test_new_fact_keys_validate(self):
        c = copy.deepcopy(self.countries)
        c["CC"]["facts"]["short_stay_zone"]["value"] = "eu"
        c["AA"]["facts"]["collapsed_services"]["value"] = "yes"
        problems = data.validate(c, self.languages)
        self.assertTrue(any("short_stay_zone" in p for p in problems))
        self.assertTrue(any("collapsed_services" in p for p in problems))

    def test_free_movement_fixture_has_no_problems(self):
        table = data.load_free_movement(helpers.FIXTURES / "free-movement.json")
        self.assertEqual(data.validate_free_movement(table, self.countries), [])

    def test_free_movement_problems_are_reported(self):
        good = data.load_free_movement(helpers.FIXTURES / "free-movement.json")[0]
        for field, bad, word in (
            ("to", ["AA", "UK"], "UK"),
            ("from", [], "from"),
            ("from", "AA", "from"),
            ("name", "", "name"),
            ("conditions", None, "conditions"),
            ("source", "", "source"),
            ("tier", "D", "tier"),
            ("date", "2026", "date"),
        ):
            problems = data.validate_free_movement([dict(good, **{field: bad})], self.countries)
            self.assertTrue(any(word in p for p in problems), (field, bad, problems))
        for field in good:
            record = {k: v for k, v in good.items() if k != field}
            problems = data.validate_free_movement([record], self.countries)
            self.assertTrue(any(f"missing {field}" in p for p in problems), (field, problems))

    def test_free_movement_wrong_shapes_are_reported(self):
        self.assertTrue(data.validate_free_movement({}, self.countries))
        self.assertTrue(data.validate_free_movement(["EU"], self.countries))

    def test_bom_json_loads(self):
        import json, tempfile, pathlib

        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "countries.json"
            p.write_text(json.dumps({"countries": self.countries}), encoding="utf-8-sig")
            self.assertIn("AA", data.load_countries(p))


if __name__ == "__main__":
    unittest.main()
