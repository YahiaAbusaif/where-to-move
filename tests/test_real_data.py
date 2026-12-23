"""Checks on the shipped data and the texts that describe it."""

import json
import re
import unittest

from tests import helpers
from tools import common
from wtm import data, knockouts

SOURCES = helpers.SKILL_DIR / "data" / "SOURCES.md"
SKILL = helpers.SKILL_DIR / "SKILL.md"
README = helpers.REPO / "README.md"
MANIFESTS = helpers.REPO / ".claude-plugin"


class RealDataTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        doc, cls.languages = common.load_data(common.DATA_DIR)
        cls.countries = doc["countries"]

    def test_real_data_validates(self):
        self.assertEqual(data.validate(self.countries, self.languages), [])

    def test_every_country_has_every_researched_key(self):
        missing = {code: sorted(common.RESEARCHED_KEYS - set(c.get("facts", {})))
                   for code, c in self.countries.items()}
        self.assertEqual({k: v for k, v in missing.items() if v}, {})

    def test_every_country_has_religion_shares(self):
        self.assertEqual([c for c, v in self.countries.items()
                          if "religion_shares" not in v.get("facts", {})], [])

    def test_no_numbeo_or_heritage_sources(self):
        bad = [f"{code}.{key}" for code, c in self.countries.items()
               for key, record in c.get("facts", {}).items()
               if re.search(r"numbeo|heritage (foundation|index)|heritage\.org|index of economic freedom",
                            record["source"], re.I)]
        self.assertEqual(bad, [])

    def test_sources_md_names_every_source(self):
        rows = "\n".join(line for line in SOURCES.read_text(encoding="utf-8").splitlines()
                         if line.startswith("|"))
        for name in ("World Bank", "Our World in Data", "UNODC", "Transparency International",
                     "OECD", "Wikidata", "Glottolog", "Pew", "Wikipedia", "UCDP",
                     "European Commission", "Visa Atlas"):
            self.assertIn(name, rows)

    def test_top_money_bands_keep_every_route(self):
        text = (helpers.SKILL_DIR / "references" / "intake-questions.md").read_text(encoding="utf-8")
        routes = [r for c in self.countries.values() for r in data.fact(c, "residence_routes")]
        kuwait = [r for r in data.fact(self.countries["KW"], "residence_routes")
                  if r["type"] == "investor"][0]
        for floor, key, thresholds in (
            (3000000, "savings", ("min_funds_usd", "min_investment_usd")),
            (45000, "income", ("min_income_usd_month",)),
        ):
            ceiling = int(re.search(rf"\b{floor} / (\d+)\.", text).group(1))
            self.assertGreater(ceiling, max(r[k] or 0 for r in routes for k in thresholds))
            if key == "savings":
                self.assertGreater(kuwait["min_investment_usd"], floor)
                answers = {"nationalities": ["BR"], "income_source": "remote_job",
                           "savings_usd": floor, "savings_band_max": ceiling}
                self.assertEqual(knockouts._route_result(kuwait, answers), "near")

    def test_version_is_0_2_0(self):
        with open(MANIFESTS / "plugin.json", encoding="utf-8") as f:
            self.assertEqual(json.load(f)["version"], "0.2.0")
        with open(MANIFESTS / "marketplace.json", encoding="utf-8") as f:
            self.assertEqual(json.load(f)["plugins"][0]["version"], "0.2.0")

    def test_no_seed_coverage_text(self):
        for path in (README, SKILL):
            self.assertNotIn("8 countries", path.read_text(encoding="utf-8"), path.name)

    def test_known_gaps_match_the_data(self):
        text = SOURCES.read_text(encoding="utf-8")
        self.assertIn("## Known gaps", text)
        section = text.split("## Known gaps", 1)[1].split("\n## ", 1)[0]
        listed = {key: codes.split() for key, codes in
                  re.findall(r"^- `(\w+)`: (.+)$", section, re.M)}
        expected = {key: sorted(code for code, c in self.countries.items()
                                if key not in c.get("facts", {})) or ["none"]
                    for key in common.IMPORTED_KEYS}
        self.assertEqual(listed, expected)


if __name__ == "__main__":
    unittest.main()
