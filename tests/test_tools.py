import contextlib
import copy
import io
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from tests import helpers
from tests.helpers import FIXTURES, REPO
from tools import coverage, merge_study
from tools.common import (
    BATCHES_PATH, DATA_DIR, IMPORTED_KEYS, LAW_KEYS, RESEARCHED_KEYS, drop_facts,
    iso3_index, load_data, merge, write_data,
)
from wtm.constants import FACT_SPECS


def fact(value, source="test"):
    return {"value": value, "date": "2026-12", "source": source, "tier": "B"}


class ToolsTests(unittest.TestCase):
    def setUp(self):
        self.doc, self.langs = load_data(FIXTURES)

    def test_key_sets_partition_fact_specs(self):
        self.assertEqual(IMPORTED_KEYS | RESEARCHED_KEYS, set(FACT_SPECS))
        self.assertFalse(IMPORTED_KEYS & RESEARCHED_KEYS)

    def test_batches_partition_real_countries(self):
        batches = json.loads(BATCHES_PATH.read_text(encoding="utf-8"))
        real, _ = load_data(DATA_DIR)
        codes = [c for b in batches.values() for c in b["codes"]]
        self.assertEqual(len(codes), len(set(codes)))
        self.assertEqual(set(codes), set(real["countries"]))

    def test_research_merge_replaces_only_listed(self):
        batch = {"countries": {"AA": {"facts": {"pr_years": fact(6)}}}}
        new, _, problems = merge(self.doc, self.langs, batch, "research")
        self.assertEqual(problems, [])
        self.assertEqual(new["countries"]["AA"]["facts"]["pr_years"]["value"], 6)
        self.assertEqual(new["countries"]["AA"]["facts"]["cpi"],
                         self.doc["countries"]["AA"]["facts"]["cpi"])

    def test_research_merge_rejects_imported_key(self):
        batch = {"countries": {"AA": {"facts": {"cpi": fact(50)}}}}
        new, _, problems = merge(self.doc, self.langs, batch, "research")
        self.assertEqual(len(problems), 1)
        self.assertEqual(new, self.doc)

    def test_research_merge_rejects_religion_shares(self):
        batch = {"countries": {"AA": {"facts": {"religion_shares": fact({"muslim": 1})}}}}
        _, _, problems = merge(self.doc, self.langs, batch, "research")
        self.assertTrue(any("imported" in p or "researched" in p for p in problems), problems)

    def test_import_merge_rejects_researched_key(self):
        batch = {"countries": {"AA": {"facts": {"residence_routes": fact([])}}}}
        new, _, problems = merge(self.doc, self.langs, batch, "import")
        self.assertEqual(len(problems), 1)
        self.assertEqual(new, self.doc)

    def test_supplement_only_fills_gaps(self):
        ok = {"countries": {"DD": {"facts": {"cpi": fact(50)}}}}
        new, _, problems = merge(self.doc, self.langs, ok, "supplement")
        self.assertEqual(problems, [])
        self.assertEqual(new["countries"]["DD"]["facts"]["cpi"]["value"], 50)
        bad = {"countries": {"AA": {"facts": {"cpi": fact(50)}}}}
        _, _, problems = merge(self.doc, self.langs, bad, "supplement")
        self.assertEqual(len(problems), 1)
        res = {"countries": {"DD": {"facts": {"pr_years": fact(3)}}}}
        _, _, problems = merge(self.doc, self.langs, res, "supplement")
        self.assertEqual(len(problems), 1)

    def test_law_merge_carries_only_law_keys(self):
        self.assertEqual(LAW_KEYS, {"citizenship_by_birth", "children_follow", "spouse_follows"})
        self.assertLessEqual(LAW_KEYS, RESEARCHED_KEYS)
        batch = {"countries": {"AA": {"facts": {"pr_years": fact(6)}}}}
        new, _, problems = merge(self.doc, self.langs, batch, "law")
        self.assertEqual(len(problems), 1)
        self.assertEqual(new, self.doc)

    def test_law_merge_replaces_only_missing_and_globalcit_facts(self):
        facts = self.doc["countries"]["AA"]["facts"]
        facts["citizenship_by_birth"] = fact("no", "GLOBALCIT v3.1")
        facts["children_follow"] = fact("no", "Nationality law art. 5")
        batch = {"countries": {"AA": {"facts": {
            "citizenship_by_birth": fact("yes", "GLOBALCIT v4.0"),
            "children_follow": fact("yes", "GLOBALCIT v4.0"),
            "spouse_follows": fact({"wife": "later", "husband": "no"}, "GLOBALCIT v4.0")}}}}
        new, _, problems = merge(self.doc, self.langs, batch, "law")
        self.assertEqual(problems, [])
        got = new["countries"]["AA"]["facts"]
        self.assertEqual(got["citizenship_by_birth"]["value"], "yes")
        self.assertEqual(got["children_follow"], facts["children_follow"])
        self.assertEqual(got["spouse_follows"]["value"], {"wife": "later", "husband": "no"})

    def test_law_merge_replaces_a_source_naming_globalcit_in_any_case(self):
        facts = self.doc["countries"]["AA"]["facts"]
        facts["children_follow"] = fact("no", "text on globalcit")
        batch = {"countries": {"AA": {"facts": {"children_follow": fact("yes", "GLOBALCIT v4.0")}}}}
        new, _, problems = merge(self.doc, self.langs, batch, "law")
        self.assertEqual(problems, [])
        self.assertEqual(new["countries"]["AA"]["facts"]["children_follow"]["value"], "yes")

    def test_research_merge_may_write_law_keys(self):
        batch = {"countries": {"AA": {"facts": {"children_follow": fact("later")}}}}
        _, _, problems = merge(self.doc, self.langs, batch, "research")
        self.assertEqual(problems, [])

    def test_bad_batch_writes_nothing(self):
        batch = {"countries": {"AA": {"facts": {"pr_years": fact("six")}},
                               "ZZ": {"facts": {"pr_years": fact(3)}}}}
        before = copy.deepcopy(self.doc)
        new_doc, new_langs, problems = merge(self.doc, self.langs, batch, "research")
        self.assertEqual(len(problems), 2)
        self.assertEqual(new_doc, before)
        self.assertEqual(new_langs, self.langs)

    def test_import_without_country_keeps_its_fact(self):
        batch = {"countries": {"BB": {"facts": {"cpi": fact(40)}}}}
        new, _, problems = merge(self.doc, self.langs, batch, "import")
        self.assertEqual(problems, [])
        self.assertEqual(new["countries"]["AA"]["facts"]["cpi"],
                         self.doc["countries"]["AA"]["facts"]["cpi"])

    def test_new_language_added(self):
        lang = {"name": "Xish", "family": "F", "branch": "B", "script": "Latn"}
        batch = {"languages": {"xx": lang}}
        _, new_langs, problems = merge(self.doc, self.langs, batch, "research")
        self.assertEqual(problems, [])
        self.assertEqual(new_langs["xx"], lang)
        self.assertNotIn("xx", self.langs)

    def test_write_data_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            write_data(tmp, self.doc, self.langs)
            first = (tmp / "countries.json").read_bytes()
            first_l = (tmp / "languages.json").read_bytes()
            doc, langs = load_data(tmp)
            write_data(tmp, doc, langs)
            self.assertEqual(first, (tmp / "countries.json").read_bytes())
            self.assertEqual(first_l, (tmp / "languages.json").read_bytes())
            self.assertTrue(first.endswith(b"}\n"))

    def test_iso3_index_aliases(self):
        c = {"XK": {"iso3": "XKX"}, "PT": {"iso3": "PRT"}}
        idx = iso3_index(c)
        self.assertEqual(idx["XKX"], "XK")
        self.assertEqual(idx["OWID_KOS"], "XK")
        self.assertEqual(idx["KSV"], "XK")
        self.assertEqual(idx["PRT"], "PT")
        self.assertNotIn("OWID_KOS", iso3_index({"PT": {"iso3": "PRT"}}))

    def test_drop_facts(self):
        doc = copy.deepcopy(self.doc)
        doc["countries"]["AA"]["facts"]["cpi"]["source"] = "Heritage x"
        changed = drop_facts(doc, "cpi", "Heritage")
        self.assertEqual(changed, ["AA"])
        self.assertNotIn("cpi", doc["countries"]["AA"]["facts"])
        self.assertIn("cpi", doc["countries"]["BB"]["facts"])

    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-m", *args], cwd=REPO,
                              capture_output=True, text=True, encoding="utf-8")

    def test_merge_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            data = tmp / "data"
            shutil.copytree(FIXTURES, data)
            good = tmp / "good.json"
            good.write_text(json.dumps({"countries": {"AA": {"facts": {"pr_years": fact(6)}}}}))
            bad = tmp / "bad.json"
            bad.write_text(json.dumps({"countries": {"ZZ": {"facts": {}}}}))
            r = self.run_cli("tools.merge_facts", str(good), "--data-dir", str(data))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("merged 1 countries, 1 facts", r.stdout)
            after_good = (data / "countries.json").read_bytes()
            r = self.run_cli("tools.merge_facts", str(bad), "--data-dir", str(data))
            self.assertEqual(r.returncode, 1)
            self.assertEqual(after_good, (data / "countries.json").read_bytes())
            r = self.run_cli("tools.coverage", "--data-dir", str(data))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("countries missing researched facts", r.stdout)
            r = self.run_cli("tools.drop_facts", "cpi", "fixture", "--data-dir", str(data))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("AA", r.stdout)


class MergeStudyTests(unittest.TestCase):
    """tools.merge_study and what coverage says, on a copy of the invented countries."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = pathlib.Path(folder.name)
        for name in ("countries", "languages", "study", "scholarships", "country-groups"):
            shutil.copy(helpers.FIXTURES / f"{name}.json", self.dir / f"{name}.json")

    def merge(self, batch, *more):
        path = self.dir / "batch.json"
        path.write_text(json.dumps(batch), encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = merge_study.main([str(path), "--data-dir", str(self.dir), *more])
        return code, out.getvalue()

    def read(self, name):
        return json.loads((self.dir / f"{name}.json").read_text(encoding="utf-8"))

    def hours(self, value):
        return {"countries": {"AA": {"facts": {"work_hours": {"value": value, "date": "2026-12", "source": "x", "tier": "A"}}}}}

    def test_a_batch_replaces_only_its_facts(self):
        self.assertEqual(self.merge(self.hours(30)), (0, "merged 1 countries, 1 facts\n"))
        facts = self.read("study")["countries"]["AA"]["facts"]
        self.assertEqual((facts["work_hours"]["value"], facts["proof_funds_usd"]["value"]), (30, 9000))

    def test_a_broken_batch_changes_nothing(self):
        before = (self.dir / "study.json").read_bytes()
        code, out = self.merge(self.hours(300))
        self.assertEqual(code, 1)
        self.assertIn("work_hours", out)
        self.assertEqual((self.dir / "study.json").read_bytes(), before)

    def test_the_first_batch_makes_the_file(self):
        (self.dir / "study.json").unlink()
        self.assertEqual(self.merge(self.hours(30))[0], 0)
        self.assertEqual(list(self.read("study")["countries"]), ["AA"])

    def test_schemes_replace_the_same_key_and_need_a_known_group(self):
        schemes = self.read("scholarships")
        changed = dict(schemes[0], places=40)
        self.assertEqual(self.merge([changed], "--schemes")[0], 0)
        now = {s["key"]: s for s in self.read("scholarships")}
        self.assertEqual((len(now), now[changed["key"]]["places"]), (len(schemes), 40))
        broken = dict(changed, open_to=dict(changed["open_to"], groups=["friends"]))
        self.assertEqual(self.merge([broken], "--schemes")[0], 1)
        self.assertEqual({s["key"]: s for s in self.read("scholarships")}, now)

    def test_coverage_counts_the_study_facts(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            coverage.main(["--data-dir", str(self.dir)])
        self.assertIn("study work_hours: 2 known, 1 stored as not found, of 3 countries", out.getvalue())
        self.assertIn("study teaching: 3 known, 0 stored as not found, of 3 countries", out.getvalue())


class BandsTests(unittest.TestCase):
    def test_prints_the_floor_limits(self):
        from tools import bands
        from wtm.constants import FLOOR_LIMITS
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            bands.main()
        for key, limit in FLOOR_LIMITS.items():
            self.assertRegex(out.getvalue(), rf"(?m)^{key} .*p20={limit:.1f}(,|$)")

    def test_prints_where_the_top_fifth_starts(self):
        from tools import bands
        from wtm.constants import TOP_FIFTH
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            bands.main()
        for key, limit in TOP_FIFTH.items():
            self.assertRegex(out.getvalue(), rf"(?m)^{key} .*p80={limit:.1f}(,|$)")

    def test_a_moved_top_fifth_is_named(self):
        from tools import bands
        moved = bands.moved({"PT": {"facts": {"schools_index": {"value": 7.0}}}})
        self.assertEqual(moved, ["TOP_FIFTH[schools_index]: now 6.4, data says 7.0"])

    def test_prints_bands_for_the_justice_scores(self):
        from tools import bands
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            bands.main()
        for key in ("cpi", "wgi_rule_of_law", "equal_law_index", "voice_score"):
            self.assertRegex(out.getvalue(), rf"(?m)^{key} \(n=\d+\): p80=[\d.]+, p60=[\d.]+, "
                                             r"p40=[\d.]+, p20=[\d.]+, lowest third=[\d.]+$")

    def test_the_printout_and_the_moved_check_share_one_table(self):
        from tools import bands
        countries = {"PT": {"facts": {"political_stability_pct": {"value": 1.0}}}}
        table = (("political_stability_pct", "STABILITY_BANDS", (50,)),)
        out = io.StringIO()
        with mock.patch.object(bands, "BANDS", table), contextlib.redirect_stdout(out):
            bands.main()
            moved = bands.moved(countries)
        self.assertRegex(out.getvalue(), r"^political_stability_pct \(n=\d+\): p50=[\d.]+, p20=")
        self.assertIn("STABILITY_BANDS: now (71.6, 57.9), data says (1.0,)", moved)

    def test_lowest_third(self):
        from tools.bands import lowest_third
        self.assertEqual(lowest_third([6, 5, 4, 3, 2, 1]), 2)
        self.assertEqual(lowest_third([1, 2, 3, 4]), 2)
        self.assertEqual(lowest_third([9]), 9)

    def test_percentile_nearest_rank(self):
        from tools.bands import percentile
        self.assertEqual(percentile([1, 2, 3, 4, 5], 60), 3)
        self.assertEqual(percentile([10.0], 80), 10.0)
        self.assertEqual(percentile([5, 1, 3], 0), 1)


if __name__ == "__main__":
    unittest.main()
