import contextlib
import datetime
import io
import pathlib
import re
import shutil
import tempfile
import unittest
from unittest import mock

from tests import helpers
from tools import bands, common, refresh
from tools.importers import oecd, owid, worldbank

TODAY = datetime.date(2026, 12, 24)


def fact(value, source):
    return {"value": value, "date": "2026-12", "source": source, "tier": "A"}


WB = "World Bank FP.CPI.TOTL.ZG, data year 2025"
WB_TAX = "World Bank GC.TAX.TOTL.GD.ZS, data year 2024"
OWID = "UNODC via Our World in Data, data year 2024"
OECD = "OECD Global Revenue Statistics, total tax revenue, data year 2024"


def importer(facts):
    """A stand-in importer: merges the facts for AA, as the real ones do."""
    def main():
        doc, languages = common.load_data(common.DATA_DIR)
        batch = {"countries": {"AA": {"facts": facts}}}
        new_doc, new_langs, problems = common.merge(doc, languages, batch, "import")
        if problems:
            return 1
        common.write_data(common.DATA_DIR, new_doc, new_langs)
        return 0
    return main


def broken():
    raise RuntimeError("host is down")


def stopped():
    raise KeyboardInterrupt


def bad_data():
    doc, languages = common.load_data(common.DATA_DIR)
    doc["countries"]["AA"]["facts"]["inflation_pct"]["value"] = "much"
    common.write_data(common.DATA_DIR, doc, languages)
    return 0


GOOD = {
    "worldbank": importer({"inflation_pct": fact(9.5, WB), "tax_revenue_pct_gdp": fact(11.0, WB_TAX)}),
    "owid": importer({"homicide_rate": fact(0.5, OWID)}),
    "oecd": importer({"tax_revenue_pct_gdp": fact(35.0, OECD)}),
}


class RefreshTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)
        for name in ("countries.json", "languages.json", "free-movement.json"):
            shutil.copy(helpers.FIXTURES / name, self.dir / name)
        doc, languages = common.load_data(self.dir)
        doc["countries"]["AA"]["facts"].update(
            inflation_pct=fact(1.0, WB), homicide_rate=fact(1.0, OWID),
            tax_revenue_pct_gdp=fact(30.0, OECD))
        common.write_data(self.dir, doc, languages)

    def refresh(self, mains=None, steps=refresh.STEPS, dry_run=False):
        out = io.StringIO()
        mains = {**GOOD, **(mains or {})}
        patches = [mock.patch.object(refresh.IMPORTERS[n], "main", f) for n, f in mains.items()]
        for p in patches:
            p.start()
        try:
            with contextlib.redirect_stdout(out):
                code = refresh.run(steps, dry_run, TODAY, self.dir)
        finally:
            for p in patches:
                p.stop()
        return code, out.getvalue()

    def value(self, key):
        return common.load_data(self.dir)[0]["countries"]["AA"]["facts"][key]["value"]

    def log(self):
        return (self.dir / "refresh-log.md").read_text(encoding="utf-8")

    def snapshot(self):
        return {p.relative_to(self.dir).as_posix(): p.read_bytes()
                for p in self.dir.rglob("*") if p.is_file()}

    def test_steps(self):
        self.assertEqual(refresh.STEPS, ("worldbank", "owid", "oecd"))

    def test_all_succeed(self):
        code, out = self.refresh()
        self.assertEqual(code, 0, out)
        self.assertEqual((self.value("inflation_pct"), self.value("homicide_rate"),
                          self.value("tax_revenue_pct_gdp")), (9.5, 0.5, 35.0))
        self.assertIn("inflation_pct (1): AA 1.0 -> 9.5", out)
        self.assertIn("inflation_pct (1): AA 1.0 -> 9.5", self.log())
        self.assertIn("## 2026-12-24", self.log())
        self.assertIn("steps: worldbank, owid, oecd", self.log())
        self.assertIn("errors: none", self.log())
        self.assertIn("9.5", (self.dir / "provenance" / "AA.md").read_text(encoding="utf-8"))
        self.assertIn("free-movement.json", out)
        self.assertIn("GLOBALCIT", out)

    def test_one_source_down(self):
        code, out = self.refresh({"owid": broken})
        self.assertEqual(code, 1, out)
        self.assertEqual((self.value("inflation_pct"), self.value("homicide_rate"),
                          self.value("tax_revenue_pct_gdp")), (9.5, 1.0, 35.0))
        self.assertIn("owid: RuntimeError: host is down", self.log())

    def test_a_nonzero_return_keeps_old_values(self):
        def writes_then_fails():
            GOOD["owid"]()
            return 1
        code, out = self.refresh({"owid": writes_then_fails})
        self.assertEqual(code, 1, out)
        self.assertEqual(self.value("homicide_rate"), 1.0)
        self.assertIn("owid: returned 1", self.log())

    def test_a_source_that_is_down_is_not_replaced_by_an_earlier_one(self):
        code, out = self.refresh({"oecd": broken})
        self.assertEqual(code, 1, out)
        self.assertEqual(self.value("tax_revenue_pct_gdp"), 30.0)
        self.assertNotIn("tax_revenue_pct_gdp (", out)

    def test_a_source_left_out_is_not_replaced(self):
        code, out = self.refresh(steps=["worldbank"])
        self.assertEqual(code, 0, out)
        self.assertEqual(self.value("tax_revenue_pct_gdp"), 30.0)
        self.assertEqual(self.value("homicide_rate"), 1.0)

    def test_a_later_source_still_wins_when_the_earlier_one_is_down(self):
        self.refresh({"worldbank": broken})
        self.assertEqual(self.value("tax_revenue_pct_gdp"), 35.0)

    def test_lists_facts_that_were_not_renewed(self):
        code, out = self.refresh({"owid": importer({})})
        self.assertEqual(code, 0, out)
        section = out.split("Not renewed", 1)[1].split("Older than", 1)[0]
        self.assertIn("homicide_rate: 1 countries", section)
        self.assertNotIn("inflation_pct", section)

    def test_lists_old_facts_by_country(self):
        doc, languages = common.load_data(self.dir)
        doc["countries"]["AA"]["facts"]["coast"] = {**fact(True, "x"), "date": "2025-01"}
        common.write_data(self.dir, doc, languages)
        out = self.refresh()[1]
        self.assertIn("AA: coast 2025-01", out)

    def test_dry_run_changes_no_file(self):
        before = self.snapshot()
        code, out = self.refresh(dry_run=True)
        self.assertEqual(code, 0, out)
        self.assertIn("inflation_pct (1): AA 1.0 -> 9.5", out)
        self.assertEqual(self.snapshot(), before)

    def test_bad_data_is_rolled_back(self):
        refresh_status = self.dir / "STATUS.md"
        refresh_status.write_text("before\n", encoding="utf-8")
        data = (self.dir / "countries.json").read_bytes()
        code, out = self.refresh({"oecd": bad_data})
        self.assertEqual(code, 1, out)
        self.assertEqual((self.dir / "countries.json").read_bytes(), data)
        self.assertEqual(refresh_status.read_text(encoding="utf-8"), "before\n")
        self.assertIn("check-data", self.log())
        self.assertIn("changed: none", self.log())

    def test_stopped_halfway_changes_nothing(self):
        before = self.snapshot()
        with self.assertRaises(KeyboardInterrupt):
            self.refresh({"owid": stopped})
        self.assertEqual(self.snapshot(), before)

    def test_stopped_while_saving_changes_nothing(self):
        before = self.snapshot()
        real, calls = refresh.os.replace, []

        def replace(src, dst):
            calls.append(dst)
            if len(calls) == 2:
                raise KeyboardInterrupt
            real(src, dst)

        with mock.patch.object(refresh.os, "replace", replace):
            with self.assertRaises(KeyboardInterrupt):
                self.refresh()
        self.assertEqual(self.snapshot(), before)

    def test_log_is_appended(self):
        (self.dir / "refresh-log.md").write_text("Log.\n\n## 2025-01-01\n", encoding="utf-8")
        self.refresh()
        self.refresh()
        self.assertTrue(self.log().startswith("Log.\n\n## 2025-01-01\n"))
        self.assertEqual(self.log().count("## 2026-12-24"), 2)

    def test_the_log_holds_no_folder_of_this_computer(self):
        def missing():
            open(common.DATA_DIR / "nothing.csv")
        self.refresh({"owid": missing})
        self.assertIn("FileNotFoundError", self.log())
        self.assertNotIn(str(pathlib.Path.home()), self.log())
        self.assertNotIn(str(pathlib.Path.home()).replace("\\", "\\\\"), self.log())

    def test_says_when_nothing_was_refreshed(self):
        code, out = self.refresh({"worldbank": broken, "owid": broken, "oecd": broken})
        self.assertEqual(code, 1, out)
        self.assertEqual(out.splitlines()[-1], "Nothing was refreshed: all 3 sources failed. "
                                               "Check the connection and run again.")
        self.assertNotIn("Not renewed", out)

    def test_says_when_the_only_source_failed(self):
        out = self.refresh({"owid": broken}, steps=["owid"])[1]
        self.assertEqual(out.splitlines()[-1], "Nothing was refreshed: owid failed. "
                                               "Check the connection and run again.")

    def test_names_the_sources_that_failed(self):
        out = self.refresh({"owid": broken}, dry_run=True)[1]
        self.assertEqual(out.splitlines()[-1], "Not refreshed: owid failed, so its old values stay.")
        self.assertIn("Not renewed by the sources that worked", out)
        out = self.refresh({"owid": broken, "oecd": broken})[1]
        self.assertEqual(out.splitlines()[-1],
                         "Not refreshed: owid, oecd failed, so their old values stay.")

    def test_says_when_the_new_data_was_not_kept(self):
        out = self.refresh({"oecd": bad_data})[1]
        self.assertEqual(out.splitlines()[-1],
                         "Nothing was refreshed: the new data was not kept, see Errors.")
        self.assertNotIn("Not renewed", out)

    def test_a_dry_run_does_not_count_files_of_the_copy(self):
        self.assertNotRegex(self.refresh(dry_run=True)[1], r"wrote \d+ files")

    def test_by_hand_list_works_from_the_repo_root(self):
        text = refresh.BY_HAND
        paths = re.findall(r"(?:skills|tools)/[\w./-]*\w", text)
        self.assertGreaterEqual(len(paths), 5, text)
        for path in paths:
            if "visa-matrix" not in path or helpers.VISA_TABLE.exists():
                self.assertTrue((helpers.REPO / path).exists(), path)
        self.assertNotRegex(text, r"[(` ]references/")
        for part in ("repo root", "python3 (python on Windows)", "Create the research/ folder",
                     "python3 -m tools.importers.globalcit research/globalcit.zip",
                     "python3 -m tools.status"):
            self.assertIn(part, text)

    def test_unknown_name(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch.object(refresh, "run") as run:
            code = refresh.main(["--only", "owid,imf"])
        self.assertEqual(code, 1)
        run.assert_not_called()
        self.assertIn("imf", out.getvalue())
        self.assertIn("worldbank, owid, oecd", out.getvalue())

    def test_only_keeps_the_order_of_the_steps(self):
        with mock.patch.object(refresh, "run", return_value=0) as run:
            refresh.main(["--only", "oecd,worldbank", "--dry-run"])
        self.assertEqual(run.call_args.args[:2], (["worldbank", "oecd"], True))


class OwnershipTest(unittest.TestCase):
    """What each importer writes today is what `owns` knows as its own. A reworded
    source fails here."""

    INDEX = {"AAA": "AA", "BBB": "BB"}

    def assert_owned(self, step, batch, keys):
        found = set()
        for code, entry in batch["countries"].items():
            for key, record in entry["facts"].items():
                found.add(key)
                self.assertEqual([s for s in refresh.STEPS if refresh.owns(s, key, record)],
                                 [step], f"{code} {key}: {record['source']}")
        self.assertEqual(found, set(keys))

    def test_world_bank(self):
        series = {code: {"AAA": {2021: 50.0, 2024: 60.0}} for code in worldbank.INDICATORS}
        series["PA.NUS.FCRF"] = {"AAA": {2019: 10.0, 2021: 10.0, 2024: 10.0},
                                 "BBB": {2024: 10.0}}
        series["PA.NUS.PRVT.PP"] = {"AAA": {2021: 5.0, 2024: 5.0}, "BBB": {2024: 100.0}}
        # AAA takes the consumer price level, BBB the GDP price level.
        series[worldbank.GDP_USD] = {"AAA": {2021: 1.0, 2024: 1.0}, "BBB": {2024: 1.0}}
        series[worldbank.GDP_PPP] = {"AAA": {2021: 2.0, 2024: 2.0}, "BBB": {2024: 2.0}}
        batch = worldbank.build_wb_facts(series, self.INDEX, "2026-12",
                                         housing={"AAA": 100.0, "USA": 200.0})
        cost = {c: e["facts"]["cost_single_usd"]["source"] for c, e in batch["countries"].items()}
        self.assertIn("PA.NUS.PRVT.PP", cost["AA"])
        self.assertIn(worldbank.GDP_USD, cost["BB"])
        self.assert_owned("worldbank", batch, (
            "inflation_pct", "unemployment_pct", "healthcare_index", "schools_index", "forests",
            "tax_revenue_pct_gdp", "import_tariff_pct", "political_stability_pct", "wgi_rule_of_law", "voice_score",
            "out_of_pocket_pct", "currency_change_5y_pct", "cost_single_usd", "housing_level",
            "utilities_index"))

    def test_our_world_in_data(self):
        charts = owid.build_owid_facts(
            {key: {"AAA": {2024: 0.5}} for key in owid.CHARTS}, self.INDEX, "2026-12")
        self.assert_owned("owid", charts, owid.CHARTS)
        religion = owid.build_religion_facts(
            {"AAA": {2020: {"muslim": 100.0}}}, self.INDEX, "2026-12")[0]
        self.assert_owned("owid", religion, ("religion_shares",))
        months = {(y, m): float(m) for y in range(2016, 2026) for m in range(1, 13)}
        temperature = owid.build_temperature_facts({"AAA": months}, self.INDEX, "2026-12")
        self.assert_owned("owid", temperature, ("coldest_month_c", "hottest_month_c"))

    def test_oecd(self):
        batch = oecd.build_tax_facts({"AAA": {2024: 30.0}}, self.INDEX, "2026-12")
        self.assert_owned("oecd", batch, ("tax_revenue_pct_gdp",))


class SourcesTest(unittest.TestCase):
    def test_every_importer_fact_in_the_data_has_one_owner_or_is_filled_by_hand(self):
        counts = dict.fromkeys(refresh.STEPS, 0)
        for country in common.load_data(common.DATA_DIR)[0]["countries"].values():
            for key, record in country["facts"].items():
                owners = [s for s in refresh.STEPS if refresh.owns(s, key, record)]
                self.assertLessEqual(len(owners), 1, record["source"])
                for step in owners:
                    counts[step] += 1
        self.assertTrue(all(counts.values()), counts)

    def test_a_supplement_is_nobodys(self):
        tw = common.load_data(common.DATA_DIR)[0]["countries"]["TW"]["facts"]["cost_single_usd"]
        self.assertFalse(any(refresh.owns(s, "cost_single_usd", tw) for s in refresh.STEPS))

    def test_shipped_band_limits_have_not_moved(self):
        self.assertEqual(bands.moved(common.load_data(common.DATA_DIR)[0]["countries"]), [])

    def test_a_moved_band_is_named(self):
        countries = {"PT": {"facts": {"cpi": fact(50, "x")}}}
        lines = bands.moved(countries)
        self.assertIn("CPI_BANDS: now (60, 45, 34, 26), data says (50, 50, 50, 50)", lines)
        self.assertEqual(len(lines), 2)

    def test_the_log_says_what_it_is(self):
        first = (common.DATA_DIR / "refresh-log.md").read_text(encoding="utf-8").splitlines()[0]
        self.assertIn("python -m tools.refresh", first)

    def test_the_named_globalcit_version_is_the_one_in_sources(self):
        text = (common.DATA_DIR / "SOURCES.md").read_text(encoding="utf-8")
        self.assertIn(f"Dataset, v{refresh.GLOBALCIT_VERSION}", text)


if __name__ == "__main__":
    unittest.main()
