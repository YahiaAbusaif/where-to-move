import unittest

from tests import helpers
from wtm import visa


class VisaTest(unittest.TestCase):
    def setUp(self):
        self.m = visa.load_visa_matrix(helpers.FIXTURES / "visa.csv")

    def test_entry_levels(self):
        for raw, level in [
            ("90", "visa_free"),
            ("visa free", "visa_free"),
            ("-1", "own"),
            ("eta", "on_arrival"),
            ("visa on arrival", "on_arrival"),
            ("e-visa", "e_visa"),
            ("visa required", "visa_required"),
            ("no admission", "no_admission"),
        ]:
            self.assertEqual(visa.entry_level(raw), level, raw)

    def test_unknown_requirement_raises(self):
        with self.assertRaises(ValueError):
            visa.entry_level("covid ban")

    def test_best_entry_uses_best_passport(self):
        self.assertEqual(visa.best_entry(self.m, ["AA", "BB"], "CC"), "visa_free")

    def test_missing_pair_is_none(self):
        self.assertIsNone(visa.best_entry(self.m, ["AA"], "ZZ"))

    def test_visa_days_holds_day_counts_only(self):
        days = visa.load_visa_days(helpers.FIXTURES / "visa.csv")
        self.assertEqual(days, {("BB", "CC"): 30, ("GG", "CC"): 90, ("JJ", "CC"): 14})

    def test_passport_strength_counts_free_and_on_arrival(self):
        self.assertEqual(visa.passport_strength(self.m, "BB"), 2)


if __name__ == "__main__":
    unittest.main()
