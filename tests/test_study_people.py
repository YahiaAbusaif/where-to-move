"""Nine invented people who want a degree abroad, on the real countries with a small made up set of study facts."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from tests import helpers
from tools import common
from wtm import data
from wtm.persona import build_answers
from wtm.study_data import validate_study
from wtm.validate import validate_answers

PEOPLE = sorted((helpers.FIXTURES / "personas_study").glob("*.json"))
FACTS = data.load_json(helpers.FIXTURES / "study_real_codes.json")
FILES = {"study.json": {"countries": FACTS["countries"]}, "scholarships.json": FACTS["schemes"],
         "country-groups.json": FACTS["groups"], "universities.json": FACTS["universities"]}


class StudyPeopleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.data_dir = Path(folder.name) / "data"
        shutil.copytree(common.DATA_DIR, cls.data_dir, ignore=shutil.ignore_patterns("provenance", "*.md"))
        for name, content in FILES.items():
            (cls.data_dir / name).write_text(json.dumps(content), encoding="utf-8")

    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-B", "-X", "utf8", str(helpers.SCRIPTS / "wtm.py"), "--data-dir",
                               str(self.data_dir), *args], capture_output=True, encoding="utf-8")

    def test_the_made_up_facts_are_valid(self):
        doc, languages = common.load_data(common.DATA_DIR)
        self.assertEqual(validate_study(
            {"countries": FACTS["countries"]}, FACTS["schemes"], FACTS["universities"], FACTS["groups"],
            doc["countries"], languages), [])

    def test_they_are_nine_and_hold_what_persona_writes(self):
        personas = data.load_json(common.DATA_DIR / "personas.json")
        self.assertEqual(len(PEOPLE), 9)
        for path in PEOPLE:
            with self.subTest(path.stem):
                stored = data.load_json(path)
                self.assertNotIn("EG", stored["nationalities"])
                self.assertEqual(validate_answers(stored), [])
                self.assertEqual(build_answers("student", stored, personas)[0], stored)

    def test_the_five_leads_differ_only_in_what_leads(self):
        five = [data.load_json(p) for p in PEOPLE if p.stem.startswith("lead_")]
        self.assertEqual({a["study"]["lead"] for a in five}, {"scholarship", "budget", "university", "balance", "value"})
        for a in five:
            for key in ("lead", "funding"):
                del a["study"][key]
        self.assertTrue(all(a == five[0] for a in five))

    def every_command(self, path):
        """What went wrong for one person, None when every command worked."""
        with tempfile.TemporaryDirectory() as folder:
            shutil.copy(path, Path(folder) / "answers.json")
            for args in (["weights"], ["rarity"], ["rank"], ["compare", "--codes", "DE,US"],
                         ["explain", "--codes", "DE,US,EG"], ["what-if", "--set", "study.after=return"]):
                p = self.run_cli(args[0], folder, *args[1:])
                if p.returncode:
                    return args, p.stdout[-600:], p.stderr[-900:]
            ranked = json.loads((Path(folder) / "ranking.json").read_text(encoding="utf-8"))["ranked"]
            text = (Path(folder) / "ranking.md").read_text(encoding="utf-8")
            return None if ranked and "## Study" in text else "no country or no section"

    def test_every_command_works_for_everybody(self):
        helpers.need_visa_table()
        with ThreadPoolExecutor(3) as pool:
            for path, problem in zip(PEOPLE, pool.map(self.every_command, PEOPLE)):
                with self.subTest(path.stem):
                    self.assertIsNone(problem)


if __name__ == "__main__":
    unittest.main()
