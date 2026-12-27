import contextlib
import io
import json
import pathlib
import shutil
import tempfile
import unittest
import zipfile
from unittest import mock

from tests import helpers
from tools import common, refresh
from tools.importers import globalcit, oecd, owid, wikidata, worldbank as wb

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

    def test_import_tariff(self):
        f = self.one({wb.TARIFF: {"AAA": {2021: 4.0, 2022: 3.456}}}, "import_tariff_pct")
        self.assertEqual((f["value"], f["data_year"], f["tier"]), (3.5, 2022, "A"))
        self.assertIn("average duty on imported goods", f["source"])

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
                    mock.patch.object(wb, "fetch_icp", lambda *_series: wb.parse_icp(icp_payload())), \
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


def icp_payload():
    return json.loads((FIXTURES / "icp.json").read_text(encoding="utf-8"))


class NewWorldBankFactTests(unittest.TestCase):
    def housing(self, prices, extra=None, level=20.0):
        """prices is {year: price level}: PPP factor over an exchange rate of 10."""
        series = {"PA.NUS.PRVT.PP": {"EGY": {y: p * 10 for y, p in prices.items()}},
                  "PA.NUS.FCRF": {"EGY": {y: 10.0 for y in prices}}, **(extra or {})}
        batch = wb.build_wb_facts(series, {"EGY": "EG"}, "2026-12",
                                  housing={"EGY": level, "USA": 200.0})
        return batch["countries"].get("EG", {}).get("facts", {}).get("housing_level")

    def test_parse_icp(self):
        self.assertEqual(wb.parse_icp(icp_payload()), {"EGY": 21.6, "USA": 214.6})

    def test_parse_icp_rejects_other_replies(self):
        no_usa = icp_payload()
        del no_usa["source"]["data"][-1]
        two_pages = dict(icp_payload(), pages=2)
        for bad in ([{"message": [{"value": "bad"}]}], {}, {"source": {"data": []}},
                    no_usa, two_pages):
            with self.assertRaises(RuntimeError, msg=bad):
                wb.parse_icp(bad)

    def test_housing_level_moves_2021_to_today(self):
        fact = self.housing({2021: 0.30, 2024: 0.15})
        self.assertEqual((fact["value"], fact["tier"], fact["data_year"]), (5.0, "C", 2021))
        self.assertIn("2024", fact["source"])

    def test_housing_level_needs_a_2021_price_level(self):
        self.assertIsNone(self.housing({2024: 0.15}))
        self.assertIsNone(self.housing({}))

    def test_housing_level_needs_a_price_level_after_2021(self):
        self.assertIsNone(self.housing({2021: 0.30}))

    def test_housing_level_needs_an_icp_value(self):
        series = {"PA.NUS.PRVT.PP": {"EGY": {2021: 3.0}}, "PA.NUS.FCRF": {"EGY": {2021: 10.0}}}
        batch = wb.build_wb_facts(series, {"EGY": "EG"}, "2026-12", housing={"USA": 200.0})
        self.assertNotIn("housing_level", batch["countries"]["EG"]["facts"])

    def test_housing_level_not_written_when_price_level_is_rejected(self):
        gdp = {"NY.GDP.PCAP.CD": {"EGY": {2024: 20000.0}},
               "NY.GDP.PCAP.PP.CD": {"EGY": {2024: 40000.0}}}
        self.assertIsNone(self.housing({2021: 0.30, 2024: 0.15}, gdp))
        self.assertIsNotNone(self.housing({2021: 0.30, 2024: 0.40}, gdp))

    def test_housing_level_not_written_when_the_2021_price_level_is_rejected(self):
        # HRV in the World Bank series: 2021 PPP in euro over a rate in kuna
        gdp = {"NY.GDP.PCAP.CD": {"EGY": {2021: 20000.0, 2024: 20000.0}},
               "NY.GDP.PCAP.PP.CD": {"EGY": {2021: 40000.0, 2024: 40000.0}}}
        self.assertIsNone(self.housing({2021: 0.08, 2024: 0.55}, gdp))
        self.assertIsNotNone(self.housing({2021: 0.55, 2024: 0.55}, gdp))

    LEVELS = {"food": {"EGY": 52.0, "USA": 130.0}, "eating_out": {"EGY": 30.0, "USA": 120.0},
              "transport": {"EGY": 66.0, "USA": 110.0}}

    def price_levels(self, prices, parts, extra=None):
        series = {"PA.NUS.PRVT.PP": {"EGY": {y: p * 10 for y, p in prices.items()}},
                  "PA.NUS.FCRF": {"EGY": {y: 10.0 for y in prices}}, **(extra or {})}
        batch = wb.build_wb_facts(series, {"EGY": "EG"}, "2026-12", parts=parts)
        return batch["countries"].get("EG", {}).get("facts", {}).get("price_levels")

    def test_price_levels_against_the_united_states_moved_to_today(self):
        fact = self.price_levels({2021: 0.30, 2024: 0.15}, self.LEVELS)
        self.assertEqual(fact["value"], {"food": 20.0, "eating_out": 12.5, "transport": 30.0})
        self.assertEqual((fact["tier"], fact["data_year"]), ("C", 2021))
        for words in ("1101000", "1111000", "1107000", "PA.NUS.PRVT.PP", "2024"):
            self.assertIn(words, fact["source"])
        self.assertTrue(refresh.owns("worldbank", "price_levels", fact))

    def test_a_missing_part_is_left_out(self):
        parts = dict(self.LEVELS, eating_out={"USA": 120.0})
        fact = self.price_levels({2021: 0.30, 2024: 0.30}, parts)
        self.assertEqual(fact["value"], {"food": 40.0, "transport": 60.0})
        nothing = {name: {"USA": 100.0} for name in self.LEVELS}
        self.assertIsNone(self.price_levels({2021: 0.30, 2024: 0.30}, nothing))

    def test_price_levels_not_written_when_the_price_level_is_rejected(self):
        gdp = {"NY.GDP.PCAP.CD": {"EGY": {2024: 20000.0}},
               "NY.GDP.PCAP.PP.CD": {"EGY": {2024: 40000.0}}}
        self.assertIsNone(self.price_levels({2021: 0.30, 2024: 0.15}, self.LEVELS, gdp))
        self.assertIsNone(self.price_levels({2024: 0.30}, self.LEVELS))

    def test_fetch_icp_asks_for_one_series(self):
        urls = []

        def read(url):
            urls.append(url)
            return (FIXTURES / ("icp.json" if "9060000" in url else "icp_parts.json")).read_bytes()

        with mock.patch.object(wb, "_read", read):
            self.assertEqual(wb.fetch_icp("1101000"), {"EGY": 52.0, "USA": 130.0})
            self.assertEqual(wb.fetch_icp()["EGY"], 21.6)
        self.assertIn("/series/1101000/", urls[0])
        self.assertEqual(urls[1], wb.ICP_URL)

    def test_voice_and_out_of_pocket(self):
        batch = wb.build_wb_facts(
            {"GOV_WGI_VA.SC": {"AAA": {2025: 28.04}},
             "SH.XPD.OOPC.CH.ZS": {"AAA": {2023: 57.25}}}, INDEX, "2026-12")
        facts = batch["countries"]["AA"]["facts"]
        self.assertEqual((facts["voice_score"]["value"], facts["voice_score"]["tier"]),
                         (28.0, "A"))
        self.assertEqual((facts["out_of_pocket_pct"]["value"],
                          facts["out_of_pocket_pct"]["data_year"]), (57.2, 2023))


def monthly_series():
    series = {(y, m): 20.0 for y in range(2016, 2026) for m in range(1, 13)}
    for y in range(2016, 2026):
        series[y, 1] = 10.0
        series[y, 7] = 30.0
    series.update({(2015, m): -50.0 for m in range(1, 13)})
    series.update({(2026, m): 99.0 for m in range(1, 12)})
    return series


class OwidNewFactTests(unittest.TestCase):
    def test_month_extremes_use_the_last_ten_complete_years(self):
        self.assertEqual(owid.month_extremes(monthly_series()), (10.0, 30.0))

    def test_month_extremes_need_ten_complete_years(self):
        series = {k: v for k, v in monthly_series().items() if k[0] > 2016}
        self.assertIsNone(owid.month_extremes(series))
        self.assertIsNone(owid.month_extremes({}))

    def test_parse_monthly_csv(self):
        text = ("\ufeffentity,code,month,temperature_2m\nA,AAA,2026-01,-2.5\n"
                "A,AAA,2026-02,\nWorld,OWID_WRL,2026-01,1\nKosovo,OWID_KOS,2026-11,3\n"
                "Region,,2026-01,1\n")
        self.assertEqual(owid.parse_monthly_csv(text),
                         {"AAA": {(2026, 1): -2.5}, "OWID_KOS": {(2026, 11): 3.0}})
        for bad in ("", "<!DOCTYPE html>", "entity,code,month,temperature_2m\n"):
            with self.assertRaises(ValueError):
                owid.parse_monthly_csv(bad)

    def test_temperature_facts(self):
        series = {"AAA": monthly_series(), "BBB": {(2025, 1): 1.0}, "ZZZ": monthly_series()}
        facts = owid.build_temperature_facts(series, OWID_INDEX, "2026-12")["countries"]
        self.assertEqual(sorted(facts), ["AA"])
        cold = facts["AA"]["facts"]["coldest_month_c"]
        self.assertEqual((cold["value"], cold["tier"], cold["data_year"]), (10.0, "A", 2025))
        self.assertIn("Contains modified Copernicus Climate Change Service information",
                      cold["source"])
        self.assertEqual(facts["AA"]["facts"]["hottest_month_c"]["value"], 30.0)

    def test_equal_law_index_keeps_three_decimals(self):
        got = owid.parse_owid_csv("entity,code,year,x,owid_region\nA,AAA,2025,0.2987,Asia\n")
        fact = owid.build_owid_facts(
            {"equal_law_index": got}, OWID_INDEX, "2026-12")["countries"]["AA"]["facts"]["equal_law_index"]
        self.assertEqual((fact["value"], fact["tier"], fact["data_year"]), (0.299, "B", 2025))
        self.assertIn("V-Dem", fact["source"])

    def test_equal_law_index_skips_a_state_that_ended(self):
        got = {"AAA": {1870: 0.2}, "BBB": {2025: 0.5}, "OWID_KOS": {2020: 0.4}}
        facts = owid.build_owid_facts({"equal_law_index": got}, OWID_INDEX, "2026-12")
        self.assertEqual(sorted(facts["countries"]), ["BB", "XK"])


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
                 "individual-liberties-and-equality-before-the-law-index": owid_text("cpi.csv"),
                 "average-monthly-surface-temperature":
                     "entity,code,month,temperature_2m\nA,AAA,2025-01,1\n",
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


LAW_INDEX = {"NAM": "NA", "XKX": "XK", "EGY": "EG"}


def law_acq(iso3, mode, article, year=2024, text="n.a."):
    return {"iso3": iso3, "year": str(year), "mode_id": mode, "article": article,
            "specification": text, "category": "n.a."}


def law_facts(rows, acq=()):
    batch = globalcit.build_facts(rows, list(acq), LAW_INDEX, "2026-12", "3.1")
    return {code: entry["facts"] for code, entry in batch["countries"].items()}


def law_value(key, **codes):
    return law_facts([helpers.globalcit_row("EGY", **codes)])["EG"][key]["value"]


class GlobalcitRuleTests(unittest.TestCase):
    def test_birth_in_the_country(self):
        for code, value in (("1", "yes"), ("2", "conditional"), ("0", "no"), ("3", "no")):
            with self.subTest(code):
                self.assertEqual(law_value("citizenship_by_birth", A02a=code), value)

    def test_unknown_birth_code_raises(self):
        with self.assertRaises(ValueError):
            law_value("citizenship_by_birth", A02a="9")

    def test_unknown_code_raises(self):
        for mode in ("A02a", "A08", "A09", "A13", "A14"):
            for code in ("8", "NA", ""):
                with self.subTest((mode, code)):
                    with self.assertRaises(ValueError) as ctx:
                        law_facts([helpers.globalcit_row("EGY", **{mode: code})])
                    self.assertIn(f"{mode}_cat", str(ctx.exception))

    def test_every_known_code_is_accepted(self):
        for mode, highest in (("A08", 7), ("A09", 2), ("A13", 4), ("A14", 2)):
            for code in range(highest + 1):
                with self.subTest((mode, code)):
                    law_facts([helpers.globalcit_row("EGY", **{mode: str(code)})])

    def test_children(self):
        for a14, a09, value in (("1", "0", "yes"), ("2", "0", "yes"), ("2", "1", "yes"),
                                ("0", "1", "later"), ("0", "2", "later"), ("0", "0", "no")):
            with self.subTest((a14, a09)):
                self.assertEqual(law_value("children_follow", A14=a14, A09=a09), value)

    def test_wife_and_husband(self):
        for a13, a08, wife, husband in (
                ("1", "0", "with_you", "with_you"), ("2", "0", "with_you", "with_you"),
                ("3", "0", "with_you", "no"), ("4", "0", "with_you", "no"),
                ("3", "2", "with_you", "later"), ("0", "1", "later", "later"),
                ("0", "2", "later", "later"), ("0", "3", "later", "no"),
                ("0", "4", "later", "no"), ("0", "5", "no", "later"),
                ("0", "6", "later", "later"), ("0", "7", "no", "no"), ("0", "0", "no", "no")):
            with self.subTest((a13, a08)):
                self.assertEqual(law_value("spouse_follows", A13=a13, A08=a08),
                                 {"wife": wife, "husband": husband})

    def test_latest_year_only(self):
        rows = [helpers.globalcit_row("EGY", year=2023, A02a="1"),
                helpers.globalcit_row("EGY", year=2024)]
        fact = law_facts(rows, [law_acq("EGY", "A02a", "OLD 1", 2023),
                                law_acq("EGY", "A02a", "EGY 4")])["EG"]["citizenship_by_birth"]
        self.assertEqual(fact["value"], "no")
        self.assertIn("A02a EGY 4,", fact["source"])
        self.assertNotIn("OLD", fact["source"])

    def test_fact_record(self):
        acq = [law_acq("EGY", "A14", "EGY 6;  \n  EGY 7;   "), law_acq("EGY", "A13", "EGY 6"),
               law_acq("EGY", "A08", "EGY 7")]
        facts = law_facts([helpers.globalcit_row("EGY", A14="2", A13="3")], acq)["EG"]
        self.assertEqual(facts["children_follow"], {
            "value": "yes", "date": "2026-12", "tier": "B", "data_year": 2024,
            "source": "GLOBALCIT Citizenship Law Dataset v3.1 (Vink et al. 2026), CC BY 4.0, "
                      "A14 EGY 6; EGY 7, law on 1 January 2024, https://hdl.handle.net/1814/73190"})
        self.assertIn(", A13 EGY 6; A08 EGY 7,", facts["spouse_follows"]["source"])

    def test_source_names_both_modes_when_children_do_not_get_it_at_once(self):
        acq = [law_acq("EGY", "A14", "No provision"), law_acq("EGY", "A09", "EGY 9")]
        fact = law_facts([helpers.globalcit_row("EGY", A09="1")], acq)["EG"]["children_follow"]
        self.assertIn(", A14 No provision; A09 EGY 9,", fact["source"])

    def test_namibia_is_matched_on_iso3(self):
        self.assertEqual(list(law_facts([helpers.globalcit_row("NAM", iso2="NA")])), ["NA"])

    def test_kosovo_alias(self):
        self.assertEqual(list(law_facts([helpers.globalcit_row("XKX", iso2="XK")])), ["XK"])

    def test_historic_state_and_row_without_modes_are_skipped(self):
        rows = [helpers.globalcit_row("YUG", iso2="NA"),
                helpers.globalcit_row("EGY", A06="NA", A02a="NA", A08="NA", A09="NA",
                                      A13="NA", A14="NA")]
        self.assertEqual(law_facts(rows), {})


class GlobalcitFatherTests(unittest.TestCase):
    TEXT = "Child of a father."

    def children(self, text=TEXT, article="1", mode="A14", **codes):
        """The source and the warnings, for a list written from TEXT in article 1."""
        listed = (mode, "1", globalcit.fingerprint(self.TEXT), globalcit.FATHER)
        rows = [helpers.globalcit_row("IRN", **(codes or {"A14": "2"}))]
        acq = [law_acq("IRN", mode, article, text=text)]
        with mock.patch.dict(globalcit.BY_FATHER, {"IRN": listed}):
            batch = globalcit.build_facts(rows, acq, {"IRN": "IR"}, "2026-12", "3.1")
            warnings = globalcit.father_warnings(rows, acq, {"IRN": "IR"})
        return batch["countries"]["IR"]["facts"]["children_follow"]["source"], warnings

    def test_unchanged_text_gets_the_words(self):
        source, warnings = self.children(text="  Child of a\n father. ")
        self.assertIn("A14 1, through the father only, law on", source)
        self.assertEqual(warnings, [])

    def test_later_through_the_father(self):
        source, warnings = self.children(mode="A09", A09="1")
        self.assertIn(", through the father only, law on", source)
        self.assertEqual(warnings, [])

    def test_widened_text_warns_and_loses_the_words(self):
        source, warnings = self.children(text="Child of a father or mother.")
        self.assertNotIn("through the father", source)
        self.assertEqual(len(warnings), 1)
        self.assertIn("IRN", warnings[0])
        self.assertIn("read the rule again", warnings[0])

    def test_new_article_with_the_same_text_warns_and_keeps_the_words(self):
        source, warnings = self.children(article="2")
        self.assertIn(", through the father only, law on", source)
        self.assertEqual(len(warnings), 1)

    def test_country_that_now_gets_it_another_way_warns(self):
        source, warnings = self.children(mode="A09", A14="2")
        self.assertNotIn("through the father", source)
        self.assertEqual(len(warnings), 1)

    def test_each_country_gets_the_words_its_text_supports(self):
        words = {iso3: entry[3] for iso3, entry in globalcit.BY_FATHER.items()
                 if entry[3] != globalcit.FATHER}
        self.assertEqual(words, {
            "CIV": "through the father, or a widowed or unmarried mother",
            "DOM": "through the father, or a mother if the father is unknown or she is the "
                   "legal guardian",
            "SUR": "through the father, or an unmarried mother",
            "TUN": "through the father, or a widowed mother"})

    def test_country_not_on_the_list_gets_no_words(self):
        rows = [helpers.globalcit_row("EGY", A14="2")]
        acq = [law_acq("EGY", "A14", "1", text="Child of a father or mother.")]
        self.assertNotIn("through the father",
                         law_facts(rows, acq)["EG"]["children_follow"]["source"])
        self.assertEqual(globalcit.father_warnings(rows, acq, LAW_INDEX), [])


def law_country(iso3, years=None, dual=None, pr_years=None, tier="C"):
    facts = {}
    for key, value in (("naturalization_years", years), ("dual_citizenship", dual),
                       ("pr_years", pr_years)):
        facts[key] = {"value": value, "date": "2026-12", "tier": tier, "source": "A page"}
    return {"name": iso3, "iso3": iso3, "capital": {"lat": 0, "lon": 0}, "facts": facts}


class GlobalcitCompareTests(unittest.TestCase):
    def state(self, fact, ours, pr_years=None, **codes):
        key = {"naturalization_years": "years", "dual_citizenship": "dual"}[fact]
        country = law_country("EGY", pr_years=pr_years, **{key: ours})
        got = globalcit.compare([helpers.globalcit_row("EGY", **codes)], {"EG": country})
        row = next(r for r in got if r["fact"] == fact)
        return row["theirs"], row["state"]

    def test_row(self):
        got = globalcit.compare([helpers.globalcit_row("EGY", A06a_yrs="10")],
                                {"EG": law_country("EGY", years=10, dual="no", tier="B")})
        self.assertEqual(got, [
            {"code": "EG", "fact": "naturalization_years", "ours": 10, "theirs": 10,
             "tier": "B", "state": "same"},
            {"code": "EG", "fact": "dual_citizenship", "ours": "no", "theirs": "yes",
             "tier": "B", "state": "differs"}])

    def test_years(self):
        for ours, pr_years, theirs, state in (
                (5, None, "5", "same"), (5, 0, "5", "same"), (10, 5, "5", "explained"),
                (10, None, "5", "differs"), (9, 5, "5", "differs"), (None, 5, "5", "differs")):
            with self.subTest((ours, pr_years, theirs)):
                self.assertEqual(self.state("naturalization_years", ours, pr_years,
                                            A06a_yrs=theirs), (int(theirs), state))

    def test_years_without_naturalization(self):
        codes = {"A06": "0", "A06a_yrs": "NA", "A06b": "9"}
        self.assertEqual(self.state("naturalization_years", None, **codes), (None, "same"))
        self.assertEqual(self.state("naturalization_years", 10, 5, **codes), (None, "differs"))

    def test_dual(self):
        for code, theirs in (("0", "yes"), ("1", "no"), ("2", "restricted"), ("3", "no")):
            with self.subTest(code):
                self.assertEqual(self.state("dual_citizenship", theirs, A06b=code), (theirs, "same"))
                other = "yes" if theirs != "yes" else "no"
                self.assertEqual(self.state("dual_citizenship", other, A06b=code),
                                 (theirs, "differs"))

    def test_declaration_alone_is_no_and_the_row_says_so(self):
        for code, note in (("1", "declaration only"), ("3", None)):
            with self.subTest(code):
                got = globalcit.compare([helpers.globalcit_row("EGY", A06b=code)],
                                        {"EG": law_country("EGY", 5, "yes")})
                row = next(r for r in got if r["fact"] == "dual_citizenship")
                self.assertEqual((row["theirs"], row.get("note")), ("no", note))

    def test_dual_without_naturalization(self):
        self.assertEqual(self.state("dual_citizenship", "no", A06="0", A06a_yrs="NA", A06b="9"),
                         (None, "differs"))

    def test_unknown_dual_code_raises(self):
        with self.assertRaises(ValueError):
            self.state("dual_citizenship", "yes", A06b="7")

    def test_codes_not_coded_give_no_row(self):
        rows = [helpers.globalcit_row("EGY", A06="NA", A06a_yrs="NA", A06b="NA"),
                helpers.globalcit_row("YUG", iso2="NA")]
        self.assertEqual(globalcit.compare(rows, {"EG": law_country("EGY", 5, "yes")}), [])

    def test_only_latest_year(self):
        rows = [helpers.globalcit_row("EGY", year=2023, A06a_yrs="10"),
                helpers.globalcit_row("EGY")]
        got = globalcit.compare(rows, {"EG": law_country("EGY", 5, "yes")})
        self.assertEqual([r["state"] for r in got], ["same", "same"])


class GlobalcitZipTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = pathlib.Path(temp.name)
        self.zip = self.dir / "renamed.zip"
        self.rows = [helpers.globalcit_row("EGY", iso2="EG", A13="3", A14="2"),
                     helpers.globalcit_row("NAM", iso2="NA", A02a="2")]
        self.acq = [law_acq("EGY", "A14", "EGY 6")]
        helpers.build_globalcit_zip(self.zip, self.rows, self.acq)
        countries = {code: {"name": code, "iso3": iso3, "capital": {"lat": 0, "lon": 0}, "facts": {}}
                     for code, iso3 in (("EG", "EGY"), ("NA", "NAM"))}
        common.write_data(self.dir, {"countries": countries}, {})

    def run_main(self, path):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = globalcit.main([str(path), "--data-dir", str(self.dir)])
        return code, out.getvalue()

    def countries(self):
        return common.load_data(self.dir)[0]["countries"]

    def test_read_zip(self):
        rows, acq, version = globalcit.read_zip(self.zip)
        self.assertEqual((rows, acq, version), (self.rows, self.acq, "3.1"))

    def test_version_comes_from_the_data_file(self):
        helpers.build_globalcit_zip(self.zip, self.rows, self.acq, version="4.0")
        self.assertEqual(globalcit.read_zip(self.zip)[2], "4.0")

    def test_import_writes_the_three_facts(self):
        code, out = self.run_main(self.zip)
        self.assertEqual(code, 0, out)
        countries = self.countries()
        self.assertEqual(countries["NA"]["facts"]["citizenship_by_birth"]["value"], "conditional")
        self.assertEqual(countries["EG"]["facts"]["spouse_follows"]["value"],
                         {"wife": "with_you", "husband": "no"})
        self.assertIn("2 countries", out)

    def test_official_fact_survives_a_second_import_and_is_printed(self):
        self.run_main(self.zip)
        doc, languages = common.load_data(self.dir)
        official = {"value": "yes", "date": "2026-12", "tier": "A", "source": "Nationality law art. 1"}
        doc["countries"]["EG"]["facts"]["children_follow"] = official
        doc["countries"]["NA"]["facts"]["citizenship_by_birth"]["value"] = "no"
        common.write_data(self.dir, doc, languages)
        code, out = self.run_main(self.zip)
        self.assertEqual(code, 0, out)
        countries = self.countries()
        self.assertEqual(countries["EG"]["facts"]["children_follow"], official)
        self.assertEqual(countries["NA"]["facts"]["citizenship_by_birth"]["value"], "conditional")
        self.assertIn("EG.children_follow: kept yes (file says yes)", out)
        self.assertNotIn("NA.citizenship_by_birth: kept", out)

    def test_main_prints_the_father_warning(self):
        doc, languages = common.load_data(self.dir)
        doc["countries"]["IR"] = {"name": "IR", "iso3": "IRN", "capital": {"lat": 0, "lon": 0}}
        common.write_data(self.dir, doc, languages)
        helpers.build_globalcit_zip(self.zip, [helpers.globalcit_row("IRN", A14="2")],
                                    [law_acq("IRN", "A14", "1", text="Child of a parent.")])
        code, out = self.run_main(self.zip)
        self.assertEqual(code, 0, out)
        self.assertIn("warning: IRN", out)

    def test_compare_writes_the_file_and_leaves_the_data(self):
        doc, languages = common.load_data(self.dir)
        doc["countries"]["EG"] = law_country("EGY", years=7, dual="yes")
        common.write_data(self.dir, doc, languages)
        before = (self.dir / "countries.json").read_bytes()
        target = self.dir / "research" / "globalcit-compare.md"
        out = io.StringIO()
        with mock.patch.object(globalcit, "COMPARE_PATH", target), contextlib.redirect_stdout(out):
            code = globalcit.main([str(self.zip), "--compare", "--data-dir", str(self.dir)])
        self.assertEqual(code, 0, out.getvalue())
        self.assertEqual((self.dir / "countries.json").read_bytes(), before)
        text = target.read_text(encoding="utf-8")
        self.assertIn("| EG | naturalization_years | 7 | 5 | C | differs |", text)
        self.assertIn("| EG | dual_citizenship | yes | yes | C | same |", text)
        self.assertIn("naturalization_years: differs C 1", out.getvalue())

    def test_compare_file_names_a_declaration_only_row(self):
        helpers.build_globalcit_zip(self.zip, [helpers.globalcit_row("EGY", A06b="1")], self.acq)
        doc, languages = common.load_data(self.dir)
        doc["countries"]["EG"] = law_country("EGY", years=5, dual="yes")
        common.write_data(self.dir, doc, languages)
        target = self.dir / "compare.md"
        with mock.patch.object(globalcit, "COMPARE_PATH", target), \
                contextlib.redirect_stdout(io.StringIO()):
            globalcit.main([str(self.zip), "--compare", "--data-dir", str(self.dir)])
        self.assertIn("| EG | dual_citizenship | yes | no (declaration only) | C | differs |",
                      target.read_text(encoding="utf-8"))

    def test_wrong_file_exits_1_and_writes_nothing(self):
        other = self.dir / "other.zip"
        with zipfile.ZipFile(other, "w") as z:
            z.writestr("notes.txt", "hello")
        no_column = self.dir / "no-column.zip"
        helpers.build_globalcit_zip(no_column, [{"iso3": "EGY", "year": "2024"}], self.acq)
        text = self.dir / "text.zip"
        text.write_text("not a zip", encoding="utf-8")
        before = (self.dir / "countries.json").read_bytes()
        for path in (other, no_column, text, self.dir / "absent.zip"):
            with self.subTest(path.name):
                code, out = self.run_main(path)
                self.assertEqual(code, 1)
                self.assertIn("GLOBALCIT", out)
                self.assertEqual((self.dir / "countries.json").read_bytes(), before)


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
