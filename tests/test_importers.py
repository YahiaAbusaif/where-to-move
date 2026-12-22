import json
import pathlib
import unittest

from tools import common
from tools.importers import wikidata

FIXTURES = pathlib.Path(__file__).resolve().parent / "fixtures"


class Iso3Tests(unittest.TestCase):
    def test_parse_iso3(self):
        payload = json.loads((FIXTURES / "wikidata_iso3.json").read_text(encoding="utf-8"))
        self.assertEqual(wikidata.parse_iso3(payload), {"PT": "PRT", "TW": "TWN"})

    def test_conflicting_iso3_raises(self):
        def row(a, b):
            return {"iso2": {"value": a}, "iso3": {"value": b}}
        payload = {"results": {"bindings": [row("PT", "PRT"), row("PT", "POR")]}}
        with self.assertRaises(ValueError) as ctx:
            wikidata.parse_iso3(payload)
        self.assertIn("PT", str(ctx.exception))


class RealDataTests(unittest.TestCase):
    def test_every_country_has_iso3(self):
        doc, _ = common.load_data(common.DATA_DIR)
        for code, country in doc["countries"].items():
            self.assertRegex(country.get("iso3", ""), r"^[A-Z]{3}$", code)

    def test_ci_capital_is_abidjan(self):
        doc, _ = common.load_data(common.DATA_DIR)
        self.assertEqual(doc["countries"]["CI"]["capital"],
                         {"name": "Abidjan", "lat": 5.36, "lon": -4.0083})


if __name__ == "__main__":
    unittest.main()
