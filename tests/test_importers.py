import contextlib
import io
import json
import pathlib
import shutil
import tempfile
import unittest
from unittest import mock

from tools import common
from tools.importers import oecd, owid, wikidata, worldbank as wb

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


WB = FIXTURES / "worldbank"
INDEX = {"AAA": "AA", "BBB": "BB", "CCC": "CC", "DDD": "DD"}


def wb_fixture_series():
    out = {}
    for path in WB.glob("*.json"):
        payload = json.loads(path.read_text(encoding="utf-8"))
        out[path.stem] = wb.parse_wb(payload)
    return out


def wb_facts(series):
    return wb.build_wb_facts(series, INDEX, "2026-12")["countries"]


class WorldBankTests(unittest.TestCase):
    def test_parse_skips_nulls_and_empty_codes(self):
        s = wb_fixture_series()["FP.CPI.TOTL.ZG"]
        self.assertEqual(s["AAA"], {2024: 4.44, 2025: 3.94})
        self.assertEqual(s["BBB"], {2024: 1.2})
        self.assertNotIn("", s)
        self.assertEqual(wb.latest({2020: 1.0, 2024: 2.0}), (2024, 2.0))
        self.assertIsNone(wb.latest({}))

    def test_aggregates_skipped(self):
        facts = wb_facts(wb_fixture_series())
        self.assertEqual(set(facts), {"AA", "BB"})

    def test_fixture_values_and_metadata(self):
        f = wb_facts(wb_fixture_series())["AA"]["facts"]
        self.assertEqual(f["inflation_pct"]["value"], 3.9)
        self.assertEqual(f["inflation_pct"]["data_year"], 2025)
        self.assertEqual(f["inflation_pct"]["date"], "2026-12")
        self.assertEqual(f["inflation_pct"]["tier"], "A")
        self.assertEqual(f["inflation_pct"]["source"],
                         "World Bank FP.CPI.TOTL.ZG, data year 2025, "
                         "https://data.worldbank.org/indicator/FP.CPI.TOTL.ZG")
        self.assertEqual(f["healthcare_index"]["value"], 7.8)
        self.assertIn("excludes social contributions", f["tax_revenue_pct_gdp"]["source"])
        self.assertEqual(f["cost_single_usd"]["tier"], "C")
        self.assertEqual(f["wgi_rule_of_law"]["value"], 70.1)

    def one(self, series, key):
        return wb.build_wb_facts(series, INDEX, "2026-12")["countries"].get("AA", {}) \
            .get("facts", {}).get(key)

    def test_tax_value_over_100_falls_back_to_earlier_year(self):
        f = self.one({"GC.TAX.TOTL.GD.ZS": {"AAA": {2019: 8.5, 2022: 61004.9}}},
                     "tax_revenue_pct_gdp")
        self.assertEqual((f["value"], f["data_year"]), (8.5, 2019))

    def test_currency_change(self):
        f = self.one({"PA.NUS.FCRF": {"AAA": {2020: 3.0939, 2025: 2.5857}}},
                     "currency_change_5y_pct")
        self.assertEqual(f["value"], 19.7)
        self.assertEqual(f["data_year"], 2025)

    def test_currency_change_needs_both_years(self):
        self.assertIsNone(self.one({"PA.NUS.FCRF": {"AAA": {2021: 3.0, 2025: 2.5}}},
                                   "currency_change_5y_pct"))

    def test_cost_below_100_is_skipped(self):
        series = {"PA.NUS.PRVT.PP": {"AAA": {2025: 0.00001}}, "PA.NUS.FCRF": {"AAA": {2025: 2.5}}}
        self.assertIsNone(self.one(series, "cost_single_usd"))
        series["PA.NUS.PRVT.PP"]["AAA"][2025] = 0.1
        self.assertEqual(self.one(series, "cost_single_usd")["value"], 100)

    def test_cost_with_old_data_year_is_skipped(self):
        old = {"PA.NUS.PRVT.PP": {"AAA": {2020: 1.0}}, "PA.NUS.FCRF": {"AAA": {2020: 2.5}}}
        self.assertIsNone(self.one(old, "cost_single_usd"))
        ok = {"PA.NUS.PRVT.PP": {"AAA": {2021: 1.0}}, "PA.NUS.FCRF": {"AAA": {2021: 2.5}}}
        self.assertEqual(self.one(ok, "cost_single_usd")["value"], 1000)

    def test_cost_model(self):
        f = self.one({"PA.NUS.PRVT.PP": {"AAA": {2025: 1.0}},
                      "PA.NUS.FCRF": {"AAA": {2025: 2.5}}}, "cost_single_usd")
        self.assertEqual(f["value"], 1000)
        self.assertIn("data year 2025", f["source"])
        self.assertIsNone(self.one({"PA.NUS.PRVT.PP": {"AAA": {2025: 1.0}}}, "cost_single_usd"))

    def cost(self, ppp, fx, level=None, gdp_year=2025):
        series = {"PA.NUS.PRVT.PP": {"AAA": {2025: ppp}}, "PA.NUS.FCRF": {"AAA": {2025: fx}}}
        if level is not None:
            series["NY.GDP.PCAP.CD"] = {"AAA": {gdp_year: 40000 * level}}
            series["NY.GDP.PCAP.PP.CD"] = {"AAA": {gdp_year: 40000}}
        return self.one(series, "cost_single_usd")

    def test_cost_in_mismatched_units_uses_gdp_price_level(self):
        f = self.cost(0.4146, 1.7352, 0.457)
        self.assertAlmostEqual(f["value"], 1143, delta=1)
        self.assertEqual((f["tier"], f["data_year"]), ("C", 2025))
        self.assertIn("NY.GDP.PCAP.CD", f["source"])
        self.assertIn("NY.GDP.PCAP.PP.CD", f["source"])
        self.assertIn("do not match", f["source"])

    def test_cost_far_above_gdp_price_level_uses_gdp(self):
        self.assertEqual(self.cost(7.9, 10.0, 0.1)["value"], 250)

    def test_cost_close_to_gdp_price_level_is_kept(self):
        f = self.cost(0.55, 1.0, 0.5)
        self.assertEqual(f, self.cost(0.55, 1.0))
        self.assertNotIn("NY.GDP", f["source"])

    def test_cost_without_gdp_for_that_year_is_unchanged(self):
        self.assertEqual(self.cost(0.4146, 1.7352)["value"], 597)
        self.assertEqual(self.cost(0.4146, 1.7352, 0.457, gdp_year=2024)["value"], 597)

    def test_minimum_cost_applies_to_the_stored_value(self):
        self.assertEqual(self.cost(0.01, 1.0, 0.5)["value"], 1250)
        self.assertIsNone(self.cost(0.5, 1.0, 0.01))

    def test_gdp_indicators_are_fetched(self):
        _, urls, _, _ = self.run_main({2025: 1.0})
        for code in ("NY.GDP.PCAP.CD", "NY.GDP.PCAP.PP.CD"):
            self.assertTrue(any(f"/indicator/{code}?" in u for u in urls), code)

    def test_malformed_first_page_raises(self):
        for payload in ([], [{"pages": 1}], [None, []], [{"pages": 1}, [], []]):
            with self.assertRaises(RuntimeError, msg=payload) as ctx:
                wb.fetch_pages("u", get=lambda url: payload)
            self.assertIn("(u)", str(ctx.exception))

    def test_empty_first_page_is_valid(self):
        for rows in ([], None):
            self.assertEqual(wb.fetch_pages("u", get=lambda url: [{"pages": 0}, rows])[1], [])

    def test_promised_page_without_rows_raises(self):
        first = [{"pages": 2}, [{"countryiso3code": "AAA", "date": "2023", "value": 1.0}]]
        for later in ([], [{"pages": 2}], [{"pages": 2}, []], [{"pages": 2}, None]):
            pages = {"u": first, "u&page=2": later}
            with self.assertRaises(RuntimeError, msg=later) as ctx:
                wb.fetch_pages("u", get=pages.__getitem__)
            self.assertIn("u&page=2", str(ctx.exception))

    def test_empty_country_list_raises(self):
        with mock.patch.object(wb, "_get", lambda url: [{"pages": 1}, []]):
            with self.assertRaises(RuntimeError) as ctx:
                wb.known_codes(["AAA"])
        self.assertIn(wb.COUNTRY_URL, str(ctx.exception))

    def test_schools_clamp(self):
        for raw, want in ((620, 10.0), (280, 0.0), (450, 5.0)):
            f = self.one({"HD.HCI.HLOS": {"AAA": {2020: raw}}}, "schools_index")
            self.assertEqual(f["value"], want)

    def test_utilities_needs_two(self):
        self.assertIsNone(self.one({"EG.ELC.ACCS.ZS": {"AAA": {2023: 100.0}}},
                                   "utilities_index"))
        f = self.one({"EG.ELC.ACCS.ZS": {"AAA": {2023: 100.0}},
                      "IT.NET.USER.ZS": {"AAA": {2019: 80.0}}}, "utilities_index")
        self.assertEqual(f["value"], 9.0)
        self.assertEqual(f["data_year"], 2019)

    def test_forests_threshold(self):
        self.assertIs(self.one({"AG.LND.FRST.ZS": {"AAA": {2022: 25.0}}}, "forests")["value"], True)
        self.assertIs(self.one({"AG.LND.FRST.ZS": {"AAA": {2022: 24.9}}}, "forests")["value"], False)

    def test_null_only_country_writes_nothing(self):
        facts = wb_facts(wb_fixture_series())
        self.assertNotIn("wgi_rule_of_law", facts["BB"]["facts"])

    def test_built_batch_merges_clean(self):
        doc, langs = common.load_data(FIXTURES)
        batch = wb.build_wb_facts(wb_fixture_series(), common.iso3_index(doc["countries"]),
                                  "2026-12")
        _, _, problems = common.merge(doc, langs, batch, "import")
        self.assertEqual(problems, [])

    def test_paging_merges_pages(self):
        pages = {
            "u": [{"pages": 2}, [{"countryiso3code": "AAA", "date": "2023", "value": 1.0}]],
            "u&page=2": [{"pages": 2}, [{"countryiso3code": "BBB", "date": "2023", "value": 2.0}]],
        }
        seen = []

        def fake(url):
            seen.append(url)
            return pages[url]

        out = wb.fetch_pages("u", get=fake)
        self.assertEqual(seen, ["u", "u&page=2"])
        self.assertEqual(wb.parse_wb(out), {"AAA": {2023: 1.0}, "BBB": {2023: 2.0}})

    def test_chunked_fetch_builds_country_lists(self):
        urls = []

        def fake(url):
            urls.append(url)
            return [{"pages": 1}, []]

        original = wb._get
        wb._get = fake
        try:
            wb.fetch_indicator("SH_UHC_SCI", 2, [f"C{i:02d}" for i in range(45)])
        finally:
            wb._get = original
        self.assertEqual(len(urls), 2)
        self.assertIn("/country/C00;C01;", urls[0])
        self.assertIn("&source=2", urls[0])
        self.assertNotIn("/country/all/", urls[1])

    def test_error_payload_raises(self):
        error = [{"message": [{"id": "120", "key": "Invalid value",
                               "value": "The provided parameter value is not valid"}]}]
        first = [{"pages": 2}, [{"countryiso3code": "AAA", "date": "2023", "value": 1.0}]]
        for pages, bad in (({"u": error}, "u"), ({"u": first, "u&page=2": error}, "u&page=2")):
            with self.assertRaises(RuntimeError) as ctx:
                wb.fetch_pages("u", get=pages.__getitem__)
            self.assertIn("The provided parameter value is not valid", str(ctx.exception))
            self.assertIn(bad, str(ctx.exception))

    def test_error_in_one_block_raises(self):
        def fake(url):
            if "C40" in url:
                return [{"message": [{"id": "120", "value": "bad block"}]}]
            return [{"pages": 1}, [{"countryiso3code": "C00", "date": "2023", "value": 1.0}]]

        with mock.patch.object(wb, "_get", fake):
            with self.assertRaises(RuntimeError) as ctx:
                wb.fetch_indicator("SH_UHC_SCI", 2, [f"C{i:02d}" for i in range(45)])
        self.assertIn("bad block", str(ctx.exception))

    def run_main(self, fx):
        """Run main() on a copy of the fixture data against a fake World Bank."""
        urls = []

        def fake(url):
            urls.append(url)
            if "/v2/country?" in url:
                return [{"pages": 1}, [{"id": "AAA"}, {"id": "BBB"}]]
            if "PA.NUS.FCRF" in url:
                return [{"pages": 1}, [{"countryiso3code": "AAA", "date": str(y), "value": v}
                                       for y, v in fx.items()]]
            return [{"pages": 1}, []]

        with tempfile.TemporaryDirectory() as tmp:
            for name in ("countries.json", "languages.json"):
                shutil.copy(FIXTURES / name, tmp)
            doc, langs = common.load_data(tmp)
            del doc["countries"]["AA"]["facts"]["currency_change_5y_pct"]
            doc["countries"]["XK"] = dict(doc["countries"]["AA"], iso3="VAT")
            common.write_data(tmp, doc, langs)
            out = io.StringIO()
            with mock.patch.object(wb, "_get", fake), \
                    mock.patch.object(common, "DATA_DIR", pathlib.Path(tmp)), \
                    contextlib.redirect_stdout(out):
                status = wb.main()
            written, _ = common.load_data(tmp)
        return status, urls, out.getvalue(), written

    def test_blocks_ask_only_for_known_codes(self):
        status, urls, _, _ = self.run_main({2025: 1.0})
        self.assertEqual(status, 0)
        blocks = [u for u in urls if "&source=2" in u]
        self.assertEqual(len(blocks), 1)
        self.assertIn("/country/AAA;BBB/", blocks[0])
        for url in blocks:
            self.assertNotIn("OWID_KOS", url)
            self.assertNotIn("VAT", url)
        self.assertEqual(sum("/v2/country?" in u for u in urls), 1)

    def currency(self, iso3, series):
        batch = wb.build_wb_facts({"PA.NUS.FCRF": {iso3: series}}, {iso3: "AA"}, "2026-12")
        return batch["countries"]["AA"]["facts"]["currency_change_5y_pct"]["value"]

    def test_currency_change_across_redenomination(self):
        self.assertEqual(self.currency(
            "HRV", {2020: 6.6141, 2022: 7.1597, 2023: 0.9248, 2025: 0.885}), -0.8)
        self.assertEqual(self.currency(
            "ZWE", {2020: 51.329, 2024: 3266.3319, 2025: 26.5962}), -99.9)

    def test_restated_series_is_not_converted_again(self):
        self.assertEqual(self.currency("BGR", {2021: 0.8456, 2025: 0.8872, 2026: 0.87}), -2.8)

    def test_old_unit_series_is_converted_at_the_switch(self):
        self.assertEqual(self.currency("BGR", {2021: 1.6538, 2025: 1.7352, 2026: 0.87}), -2.8)

    def test_redenomination_after_series_end_changes_nothing(self):
        series = {"PA.NUS.FCRF": {"BGR": {y: 1.7 for y in range(2020, 2025)}}}
        series["PA.NUS.FCRF"]["BGR"][2025] = 1.6
        batch = wb.build_wb_facts(series, {"BGR": "BG"}, "2026-12")
        fact = batch["countries"]["BG"]["facts"]["currency_change_5y_pct"]
        self.assertEqual(fact["value"], 6.2)

    def test_unexplained_gain_is_not_written_and_is_reported(self):
        status, _, out, written = self.run_main({2020: 4.0, 2025: 2.5})
        self.assertEqual(status, 0)
        self.assertNotIn("currency_change_5y_pct",
                         written["countries"]["AA"].get("facts", {}))
        self.assertIn("AA: currency_change_5y_pct 60.0", out)
        self.assertIn("probable change of currency", out)
        self.assertIn("REDENOMINATIONS", out)

    def test_block_page_raises(self):
        with self.assertRaises(RuntimeError) as ctx:
            wb.decode_wb(b"<!DOCTYPE html><html><title>5xx Error Page</title>")
        self.assertIn("did not return data", str(ctx.exception))
        self.assertEqual(wb.decode_wb(b'[{"page":1},[]]'), [{"page": 1}, []])


OWID = FIXTURES / "owid"
OWID_INDEX = {"AAA": "AA", "BBB": "BB", "OWID_KOS": "XK"}


def owid_text(name):
    return (OWID / name).read_text(encoding="utf-8")


class OwidTests(unittest.TestCase):
    def test_parse_owid(self):
        got = owid.parse_owid_csv(owid_text("homicide.csv"))
        self.assertEqual(got["AAA"], {2019: 1.234, 2021: 2.345})
        self.assertEqual(got["BBB"], {2020: 0.5})
        self.assertNotIn("", got)

    def test_owid_aggregates_skipped(self):
        got = owid.parse_owid_csv(owid_text("homicide.csv"))
        self.assertNotIn("OWID_WRL", got)
        batch = owid.build_owid_facts(
            {"homicide_rate": got}, OWID_INDEX, "2026-12")
        self.assertEqual(sorted(batch["countries"]), ["AA", "BB", "XK"])

    def test_owid_kosovo_alias(self):
        got = owid.parse_owid_csv(owid_text("homicide.csv"))
        self.assertIn("OWID_KOS", got)
        batch = owid.build_owid_facts({"homicide_rate": got}, OWID_INDEX, "2026-12")
        fact = batch["countries"]["XK"]["facts"]["homicide_rate"]
        self.assertEqual(fact["value"], 2.51)
        self.assertEqual(fact["data_year"], 2020)

    def test_homicide_fact(self):
        got = owid.parse_owid_csv(owid_text("homicide.csv"))
        batch = owid.build_owid_facts({"homicide_rate": got}, OWID_INDEX, "2026-12")
        fact = batch["countries"]["AA"]["facts"]["homicide_rate"]
        self.assertEqual(fact, {
            "value": 2.35, "date": "2026-12", "tier": "A", "data_year": 2021,
            "source": "UNODC via Our World in Data, data year 2021"})

    def test_cpi_is_int(self):
        got = owid.parse_owid_csv(owid_text("cpi.csv"))
        batch = owid.build_owid_facts({"cpi": got}, OWID_INDEX, "2026-12")
        fact = batch["countries"]["AA"]["facts"]["cpi"]
        self.assertEqual(fact["value"], 71)
        self.assertIsInstance(fact["value"], int)
        self.assertEqual(fact["data_year"], 2024)
        self.assertEqual(
            fact["source"],
            "Transparency International CPI 2024 (CC BY-ND 4.0) via Our World in Data")
        self.assertEqual(batch["countries"]["BB"]["facts"]["cpi"]["value"], 26)

    def test_block_page_raises(self):
        for text in ("<!DOCTYPE html><html>Blocked</html>", "", "a,b\n1,2\n",
                     "Entity,Code,Year,v\n"):
            with self.assertRaises(ValueError):
                owid.parse_owid_csv(text)


RELIGION_INDEX = {"AAA": "AA", "BBB": "BB", "CCC": "CC"}


class OwidReligionTests(unittest.TestCase):
    def build(self):
        got = owid.parse_religion_csv(owid_text("religion.csv"))
        return owid.build_religion_facts(got, RELIGION_INDEX, "2026-12")

    def test_latest_year_rounded_and_small_faiths_dropped(self):
        batch, _ = self.build()
        self.assertEqual(batch["countries"]["AA"]["facts"]["religion_shares"], {
            "value": {"christian": 0.2, "muslim": 0.75, "buddhist": 0.01,
                      "other": 0.01, "none": 0.03},
            "date": "2026-12", "tier": "B", "data_year": 2020,
            "source": "Pew Research Center (2025), via Our World in Data, data year 2020, "
                      "https://ourworldindata.org/grapher/share-of-population-by-religious-affiliation"})

    def test_row_without_numbers_is_skipped(self):
        batch, _ = self.build()
        fact = batch["countries"]["BB"]["facts"]["religion_shares"]
        self.assertEqual((fact["data_year"], fact["value"]), (2010, {"christian": 0.6, "none": 0.4}))

    def test_bad_total_is_not_written_and_is_reported(self):
        batch, rejected = self.build()
        self.assertNotIn("CC", batch["countries"])
        self.assertEqual(rejected, [("CC", 2020, 0.6)])

    def test_regions_and_unknown_codes_are_skipped(self):
        batch, _ = self.build()
        self.assertEqual(sorted(batch["countries"]), ["AA", "BB"])

    def test_missing_column_raises(self):
        text = owid_text("religion.csv").replace("share__religion_jews", "jews")
        for bad in (text, "", "<!DOCTYPE html>", owid_text("religion.csv").splitlines()[0]):
            with self.assertRaises(ValueError):
                owid.parse_religion_csv(bad)

    def test_main_writes_nothing_without_the_expected_columns(self):
        texts = {"homicide-rate-unodc": owid_text("homicide.csv"),
                 "ti-corruption-perception-index": owid_text("cpi.csv"),
                 "share-of-population-by-religious-affiliation": "entity,code,year,x\nA,AAA,2020,1\n"}
        with mock.patch.object(owid, "fetch_csv", texts.__getitem__), \
                mock.patch.object(common, "write_data") as write:
            with self.assertRaises(ValueError):
                owid.main()
        write.assert_not_called()


OECD = pathlib.Path(__file__).parent / "fixtures" / "oecd"
OECD_INDEX = {"FIN": "FI", "JPN": "JP", "NOR": "NO"}


def oecd_text():
    return (OECD / "rsglobal.csv").read_text(encoding="utf-8")


class OecdTests(unittest.TestCase):
    def test_parse_sdmx(self):
        got = oecd.parse_sdmx_csv(oecd_text())
        self.assertEqual(got["JPN"], {2023: 32.281904, 2024: 32.37479331})
        self.assertEqual(sorted(got["FIN"]), [2022, 2023])

    def test_tax_latest_year(self):
        got = oecd.parse_sdmx_csv(oecd_text())
        batch = oecd.build_tax_facts(got, OECD_INDEX, "2026-12")
        fact = batch["countries"]["NO"]["facts"]["tax_revenue_pct_gdp"]
        self.assertEqual(fact, {
            "value": 38.6, "date": "2026-12", "tier": "A", "data_year": 2025,
            "source": "OECD Global Revenue Statistics, total tax revenue "
                      "including social contributions, % of GDP, data year 2025"})
        jp = batch["countries"]["JP"]["facts"]["tax_revenue_pct_gdp"]
        self.assertEqual((jp["value"], jp["data_year"]), (32.4, 2024))

    def test_oecd_aggregates_skipped(self):
        got = oecd.parse_sdmx_csv(oecd_text())
        self.assertIn("OECD", got)
        self.assertIn("LAC", got)
        batch = oecd.build_tax_facts(got, OECD_INDEX, "2026-12")
        self.assertEqual(sorted(batch["countries"]), ["FI", "JP", "NO"])

    def test_zero_observation_ignored(self):
        text = ("REF_AREA,TIME_PERIOD,OBS_VALUE\n"
                "FIN,2025,0\nFIN,2024,15.0\nNOR,2025,0\n")
        got = oecd.parse_sdmx_csv(text)
        batch = oecd.build_tax_facts(got, OECD_INDEX, "2026-12")
        fact = batch["countries"]["FI"]["facts"]["tax_revenue_pct_gdp"]
        self.assertEqual((fact["value"], fact["data_year"]), (15.0, 2024))
        self.assertNotIn("NO", batch["countries"])

    def test_block_page_raises(self):
        for text in ("<!DOCTYPE html><html>Blocked</html>", "", "a,b\n1,2\n",
                     "REF_AREA,TIME_PERIOD,OBS_VALUE\n"):
            with self.assertRaises(ValueError):
                oecd.parse_sdmx_csv(text)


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
