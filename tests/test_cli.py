import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

from tests import helpers
from tests.scoring_helpers import answers
from tests.study_helpers import load, student
from wtm.constants import CATEGORY_KEYS

CLI = helpers.SCRIPTS / "wtm.py"


def known(**overrides):
    """The base answers with a passport the fixture data has."""
    return answers(**dict({"nationalities": ["BB"]}, **overrides))


class CliCase(unittest.TestCase):
    """A folder with the invented data and an empty plan."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = pathlib.Path(self.tmp.name)
        self.data_dir = root / "data"
        self.data_dir.mkdir()
        shutil.copy(helpers.FIXTURES / "countries.json", self.data_dir / "countries.json")
        shutil.copy(helpers.FIXTURES / "languages.json", self.data_dir / "languages.json")
        shutil.copy(helpers.FIXTURES / "visa.csv", self.data_dir / "visa-matrix.csv")
        shutil.copy(helpers.FIXTURES / "free-movement.json", self.data_dir / "free-movement.json")
        self.ws = root / "relocation-plan"
        self.ws.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args):
        cmd = [sys.executable, str(CLI), "--data-dir", str(self.data_dir), "--today", "2026-12-21", *args]
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")

    def write_answers(self, a):
        (self.ws / "answers.json").write_text(json.dumps(a), encoding="utf-8")

    def add_study_files(self):
        for name in ("study", "scholarships", "universities", "country-groups"):
            shutil.copy(helpers.FIXTURES / f"{name}.json", self.data_dir / f"{name}.json")


class CliTest(CliCase):
    def test_cli_check_data_on_fixture_exits_0(self):
        p = self.run_cli("check-data")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("0 problems", p.stdout)

    LIVE = {"BB": {"usd_month": 1900, "city": "Bee", "read": "2026-12", "for": {
        "housing": "own_room", "area": "ordinary", "food": "mixed", "transport": "public", "adults": 1, "children": 0}}}

    def rank_with_live(self, live, **kw):
        kw = dict({"lifestyle": {"housing": "own_room"}}, **kw)
        self.write_answers(known(importance=dict({k: "none" for k in CATEGORY_KEYS}, cost="very"), **kw))
        (self.ws / "live-costs.json").write_text(json.dumps(live), encoding="utf-8")
        self.run_cli("weights", str(self.ws))
        return self.run_cli("rank", str(self.ws))

    def test_live_costs_are_read_by_rank_and_compare(self):
        p = self.rank_with_live(self.LIVE)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertNotIn("live cost", p.stdout)
        self.assertIn("| 1,900 |", (self.ws / "ranking.md").read_text(encoding="utf-8"))
        self.assertEqual(self.run_cli("compare", str(self.ws), "--codes", "BB").returncode, 0)
        self.assertIn("| 1,900 |", (self.ws / "comparison.md").read_text(encoding="utf-8"))
        self.assertIn("1,900 USD a month", self.run_cli("explain", str(self.ws), "--codes", "BB").stdout)

    def test_a_live_cost_for_other_answers_is_named(self):
        p = self.rank_with_live(self.LIVE, lifestyle={"housing": "own_flat"})
        self.assertIn("The live cost of BB was for other answers and is not used", p.stdout)
        self.assertNotIn("1,900", (self.ws / "ranking.md").read_text(encoding="utf-8"))

    def test_bad_live_costs_stop_every_command_that_reads_them(self):
        self.rank_with_live(self.LIVE)
        (self.ws / "live-costs.json").write_text(json.dumps({"BB": dict(self.LIVE["BB"], usd_month=0)}), encoding="utf-8")
        for args in (["rank"], ["rarity"], ["compare", "--codes", "BB"], ["explain", "--codes", "BB"],
                     ["what-if", "--set", "budget_usd=900"]):
            p = self.run_cli(args[0], str(self.ws), *args[1:])
            self.assertEqual(p.returncode, 1, args)
            self.assertIn("BB.usd_month", p.stdout, args)
            self.assertNotIn("Traceback", p.stderr, args)

    def test_a_verified_cost_with_a_lifestyle_is_named(self):
        (self.ws / "verified-scores.json").write_text(json.dumps({"BB": {"cost": 9}}), encoding="utf-8")
        self.assertIn("verified cost score of BB", self.rank_with_live({}).stdout)

    def test_check_data_reads_the_study_files(self):
        self.add_study_files()
        self.assertEqual(self.run_cli("check-data").returncode, 0)
        path = self.data_dir / "scholarships.json"
        path.write_text(path.read_text(encoding="utf-8").replace('"oda"', '"friends"', 1), encoding="utf-8")
        p = self.run_cli("check-data")
        self.assertEqual(p.returncode, 1)
        self.assertIn("'friends' is not in country-groups.json", p.stdout)

    def test_bad_study_facts_stop_every_command_that_reads_them(self):
        self.add_study_files()
        self.write_answers(student(auto_exclusions_kept=["CC"], nationalities=["BB"]))
        self.assertEqual(self.run_cli("weights", str(self.ws)).returncode, 0)
        own = {"countries": {"AA": {"facts": {"work_hours": dict(load("study")["countries"]["AA"]["facts"]["work_hours"])}}}}
        for hours, code in ((40, 0), (400, 1)):
            own["countries"]["AA"]["facts"]["work_hours"]["value"] = hours
            (self.ws / "study-facts.json").write_text(json.dumps(own), encoding="utf-8")
            for args in (["rank"], ["rarity"], ["compare", "--codes", "BB"], ["explain", "--codes", "BB"],
                         ["what-if", "--set", "budget_usd=900"]):
                p = self.run_cli(args[0], str(self.ws), *args[1:])
                self.assertEqual(p.returncode, code, (args, p.stdout, p.stderr))
                self.assertEqual("work_hours" in p.stdout, bool(code), args)
                self.assertNotIn("Traceback", p.stderr, args)

    def test_a_scholarship_read_live_replaces_the_stored_one(self):
        self.add_study_files()
        self.write_answers(student(savings_usd=20000, budget_usd=1600, auto_exclusions_kept=["CC"]))
        self.run_cli("weights", str(self.ws))
        own = dict(load("scholarships")[4], name="Corrected Award")
        (self.ws / "study-facts.json").write_text(json.dumps({"countries": {}, "scholarships": [own]}), encoding="utf-8")
        p = self.run_cli("rank", str(self.ws))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        text = (self.ws / "ranking.md").read_text(encoding="utf-8")
        self.assertIn("Schemes across many countries: Corrected Award", text)
        self.assertNotIn("Worldwide", text)

    def test_study_facts_are_not_read_for_others(self):
        self.write_answers(known(importance=dict({k: "none" for k in CATEGORY_KEYS}, cost="very")))
        (self.ws / "study-facts.json").write_text("{", encoding="utf-8")
        self.run_cli("weights", str(self.ws))
        self.assertEqual(self.run_cli("rank", str(self.ws)).returncode, 0)

    def test_cli_check_data_reports_missing_free_movement(self):
        (self.data_dir / "free-movement.json").unlink()
        p = self.run_cli("check-data")
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("free-movement.json is missing", p.stdout)

    def test_cli_check_data_reports_bad_free_movement(self):
        path = self.data_dir / "free-movement.json"
        path.write_text(path.read_text(encoding="utf-8").replace('"CC"', '"UK"'), encoding="utf-8")
        p = self.run_cli("check-data")
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("'UK'", p.stdout)

    def test_cli_rank_uses_free_movement(self):
        self.write_answers(known(nationalities=["AA"], current_country="DD", monthly_income_usd=0, savings_usd=0,
                                   importance={k: "nice" for k in CATEGORY_KEYS}))
        self.assertEqual(self.run_cli("weights", str(self.ws)).returncode, 0)
        p = self.run_cli("rank", str(self.ws))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("free-movement", (self.ws / "ranking.md").read_text(encoding="utf-8"))

    def test_cli_rank_checks_visit_length(self):
        self.write_answers(known(stay="short_visits", visit_days=60, auto_exclusions_kept=["CC"],
                                 importance={k: "nice" for k in CATEGORY_KEYS}))
        self.assertEqual(self.run_cli("weights", str(self.ws)).returncode, 0)
        p = self.run_cli("rank", str(self.ws))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("short-visa:30", (self.ws / "ranking.md").read_text(encoding="utf-8"))

    def test_cli_weights_all_none_exits_1(self):
        self.write_answers(known(importance={k: "none" for k in CATEGORY_KEYS}))
        p = self.run_cli("weights", str(self.ws))
        self.assertEqual(p.returncode, 1)
        self.assertIn("Doesn't matter", p.stdout + p.stderr)

    def test_cli_exclusions_lists_war(self):
        self.write_answers(known(importance={k: "nice" for k in CATEGORY_KEYS}))
        p = self.run_cli("exclusions", str(self.ws))
        self.assertEqual(p.returncode, 0)
        self.assertIn("CC", p.stdout)

    def test_cli_exclusions_counts_each_reason_first(self):
        self.write_answers(known(importance={k: "nice" for k in CATEGORY_KEYS}))
        p = self.run_cli("exclusions", str(self.ws))
        lines = p.stdout.splitlines()
        self.assertEqual(lines[0], "Automatic exclusions: 1 (active war 1)")
        self.assertIn("CC", lines[1])

    def test_cli_exclusions_leaves_out_the_current_country(self):
        self.write_answers(known(importance={k: "nice" for k in CATEGORY_KEYS}, current_country="CC"))
        p = self.run_cli("exclusions", str(self.ws))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertNotIn("CC", p.stdout)
        self.assertIn("No automatic exclusions.", p.stdout)

    def test_cli_exclusions_leaves_out_what_they_brought_back(self):
        for key in ("kept_countries", "auto_exclusions_kept"):
            self.write_answers(known(importance={k: "nice" for k in CATEGORY_KEYS}, **{key: ["CC"]}))
            p = self.run_cli("exclusions", str(self.ws))
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            self.assertIn("No automatic exclusions.", p.stdout, key)

    def test_cli_rank_exit_0_and_summary(self):
        self.write_answers(known(importance={k: "nice" for k in CATEGORY_KEYS}, auto_exclusions_kept=["CC"]))
        self.assertEqual(self.run_cli("weights", str(self.ws)).returncode, 0)
        p = self.run_cli("rank", str(self.ws))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("Ranked", p.stdout)
        self.assertTrue((self.ws / "ranking.md").exists())

    def ranked(self, **overrides):
        """The countries of ranking.json by code, and what the command printed."""
        self.write_answers(known(auto_exclusions_kept=["CC"], **overrides))
        self.assertEqual(self.run_cli("weights", str(self.ws)).returncode, 0)
        p = self.run_cli("rank", str(self.ws))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        rows = json.loads((self.ws / "ranking.json").read_text(encoding="utf-8"))["ranked"]
        return {row["code"]: row for row in rows}, p.stdout

    def test_rank_without_the_visa_table(self):
        nice = {k: "nice" for k in CATEGORY_KEYS}
        _rows, said = self.ranked(importance=nice)
        self.assertNotIn("No visa table", said)
        (self.data_dir / "visa-matrix.csv").unlink()
        rows, said = self.ranked(importance=nice, nationalities=["BB"], current_country="AA")
        self.assertEqual(said.count("No visa table: check entry rules live."), 1)
        self.assertIn("No visa table: check entry rules live.", (self.ws / "ranking.md").read_text(encoding="utf-8"))
        self.assertGreater(len(rows), 1)
        for code, row in rows.items():
            self.assertEqual("missing:entry" in row["flags"], code != "BB", code)
        self.assertEqual(self.run_cli("rarity", str(self.ws)).stdout.count("No visa table"), 1)

    def test_an_entry_must_without_the_visa_table_removes_nobody(self):
        wants = {k: "nice" for k in CATEGORY_KEYS}
        before, _said = self.ranked(importance=wants)
        (self.data_dir / "visa-matrix.csv").unlink()
        after, _said = self.ranked(importance=dict(wants, entry="must"))
        self.assertEqual(set(after), set(before))
        others = [row for code, row in after.items() if code != "BB"]
        self.assertTrue(others)
        for row in others:
            self.assertTrue({"missing:entry", "unknown-must:entry"} <= set(row["flags"]), row["flags"])

    def test_cli_rank_with_nothing_left_does_not_blame_a_must_have(self):
        self.write_answers(known(importance={k: "nice" for k in CATEGORY_KEYS}, auto_exclusions_kept=["CC"],
                                 blacklist=["BB", "CC", "DD"]))
        self.assertEqual(self.run_cli("weights", str(self.ws)).returncode, 0)
        p = self.run_cli("rank", str(self.ws))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("No country passed all the filters.", p.stdout)
        self.assertNotIn("must", p.stdout)

    def test_cli_rank_without_weights_exits_1(self):
        self.write_answers(known(importance={k: "nice" for k in CATEGORY_KEYS}))
        p = self.run_cli("rank", str(self.ws))
        self.assertEqual(p.returncode, 1)
        self.assertIn("weights", p.stdout + p.stderr)

    def test_cli_weights_invalid_answers_exits_1(self):
        self.write_answers(known(importance={k: "nice" for k in CATEGORY_KEYS}, income_source="freelance"))
        p = self.run_cli("weights", str(self.ws))
        self.assertEqual(p.returncode, 1)
        self.assertIn("income_source", p.stdout)
        self.assertNotIn("Traceback", p.stderr)

    def test_cli_unknown_country_code_exits_1(self):
        for command in ("weights", "exclusions", "rank"):
            self.write_answers(known(importance={k: "nice" for k in CATEGORY_KEYS}, nationalities=["UK"]))
            p = self.run_cli(command, str(self.ws))
            self.assertEqual(p.returncode, 1, command)
            self.assertIn("nationalities: 'UK'", p.stdout)
            self.assertIn("GB", p.stdout)
            self.assertNotIn("Traceback", p.stderr)

    def test_cli_rank_unknown_weight_key_exits_1(self):
        self.write_answers(known(importance={k: "nice" for k in CATEGORY_KEYS}))
        w = {k: 0 for k in CATEGORY_KEYS}
        w["rule of law"] = 100
        (self.ws / "weights.json").write_text(json.dumps(w), encoding="utf-8")
        p = self.run_cli("rank", str(self.ws))
        self.assertEqual(p.returncode, 1)
        self.assertIn("rule of law", p.stdout)

    def compare(self, *args, **overrides):
        self.write_answers(known(importance={k: "nice" for k in CATEGORY_KEYS}, **overrides))
        return self.run_cli("compare", str(self.ws), *args)

    def written(self):
        return (self.ws / "comparison.md").read_text(encoding="utf-8")

    def test_compare_without_ranking_or_codes_explains(self):
        p = self.compare()
        self.assertEqual(p.returncode, 1)
        self.assertIn("Run rank first or pass --codes", p.stdout)
        self.assertFalse((self.ws / "comparison.md").exists())

    def test_compare_codes_writes_comparison(self):
        p = self.compare("--codes", "bb, AA", rent_now_usd=250)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("comparison.md", p.stdout)
        text = self.written()
        self.assertLess(text.index("## Betaland compared with Alphaland"),
                        text.index("## Alphaland compared with Alphaland"))

    def test_compare_defaults_to_the_first_10_of_the_ranking(self):
        codes = ["BB"] * 10 + ["CC"]
        ranking = {"ranked": [{"code": c} for c in codes]}
        (self.ws / "ranking.json").write_text(json.dumps(ranking), encoding="utf-8")
        p = self.compare()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(self.written().count("## Betaland"), 10)
        self.assertNotIn("Gammaland", self.written())

    def test_compare_unknown_code_exits_1(self):
        p = self.compare("--codes", "BB,UK")
        self.assertEqual(p.returncode, 1)
        self.assertIn("'UK' is not a country in the data, use GB", p.stdout)
        self.assertNotIn("Traceback", p.stderr)

    def test_compare_broken_ranking_exits_1_plainly(self):
        (self.ws / "ranking.json").write_text("{", encoding="utf-8")
        p = self.compare()
        self.assertEqual(p.returncode, 1)
        self.assertIn("ranking.json is not valid", p.stdout)
        self.assertNotIn("Traceback", p.stderr)

    def test_cli_missing_answers_exits_1_plainly(self):
        p = self.run_cli("weights", str(self.ws))
        self.assertEqual(p.returncode, 1)
        self.assertIn("answers.json", p.stdout)
        self.assertNotIn("Traceback", p.stderr)


if __name__ == "__main__":
    unittest.main()
