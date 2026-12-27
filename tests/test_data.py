import copy
import datetime
import unittest

from tests import helpers
from wtm import data
from wtm.constants import FACT_SPECS


class DictEnumKeysTest(unittest.TestCase):
    def problems(self, value):
        record = {"value": value, "date": "2026-12", "source": "test", "tier": "B"}
        country = {"name": "A", "capital": {"lat": 0, "lon": 0},
                   "facts": {"spouse_follows": record}}
        return data.validate({"AA": country}, {})

    def test_spouse_follows_needs_exactly_wife_and_husband(self):
        self.assertEqual(self.problems({"wife": "with_you", "husband": "no"}), [])
        for bad in ({"wife": "later"}, {}, {"wife": "later", "husband": "no", "partner": "no"},
                    {"wife": "later", "husband": "yes"}, "later"):
            with self.subTest(str(bad)):
                self.assertTrue(self.problems(bad))

    def test_children_and_spouse_may_be_not_settled_but_birth_may_not(self):
        record = {"value": None, "date": "2026-12", "source": "Not settled: test", "tier": "C"}
        country = {"name": "A", "capital": {"lat": 0, "lon": 0}, "facts": {}}
        for key, problems in (("children_follow", []), ("spouse_follows", []),
                              ("citizenship_by_birth", ["AA.citizenship_by_birth: value is null"])):
            with self.subTest(key):
                country["facts"] = {key: record}
                self.assertEqual(data.validate({"AA": country}, {}), problems)

    def test_dict_enum_without_keys_takes_any(self):
        record = {"value": {"muslim": "many"}, "date": "2026-12", "source": "test", "tier": "C"}
        country = {"name": "A", "capital": {"lat": 0, "lon": 0},
                   "facts": {"worship_access": record}}
        self.assertEqual(data.validate({"AA": country}, {}), [])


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

    def test_a_route_length_is_whole_months(self):
        routes = self.countries["BB"]["facts"]["residence_routes"]["value"]
        routes[0]["max_months"] = 18
        self.assertEqual(data.validate(self.countries, self.languages), [])
        for wrong in (0, 1.5, "18", True):
            routes[0]["max_months"] = wrong
            self.assertTrue(any("max_months: expected a whole number above 0" in p
                                for p in data.validate(self.countries, self.languages)), wrong)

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


class TestPriceLevels(unittest.TestCase):
    def problems(self, value):
        found = []
        data._check_value("BR.price_levels", value, FACT_SPECS["price_levels"], {}, found)
        return found

    def test_some_of_the_three_parts_and_no_other(self):
        self.assertEqual(self.problems({"food": 80.0, "transport": 50.0}), [])
        for bad in ({}, {"rent": 10.0}, {"food": -1}, {"food": "80"}, [80]):
            self.assertTrue(self.problems(bad), bad)


if __name__ == "__main__":
    unittest.main()
