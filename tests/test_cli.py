import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

from tests import helpers
from tests.scoring_helpers import answers
from wtm.constants import CATEGORY_KEYS

CLI = helpers.SCRIPTS / "wtm.py"


def known(**overrides):
    """The base answers with a passport the fixture data has."""
    return answers(**dict({"nationalities": ["BB"]}, **overrides))


class CliTest(unittest.TestCase):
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

    def test_cli_check_data_on_fixture_exits_0(self):
        p = self.run_cli("check-data")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("0 problems", p.stdout)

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
