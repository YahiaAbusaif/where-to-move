import contextlib
import importlib.util
import io
import pathlib
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

from tests import helpers
from tools import install
from wtm import people

SKILL = helpers.SKILL_DIR / "SKILL.md"
PRIVACY = helpers.SKILL_DIR / "references" / "privacy.md"


class PeopleTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name) / "relocation-plan"

    def test_each_person_gets_a_folder_with_a_facts_file(self):
        me, new = people.open_person(self.root, "me")
        amal, _ = people.open_person(self.root, "Amal K.")
        self.assertTrue(new)
        self.assertEqual((me.name, amal.name), ("me", "amal-k"))
        self.assertTrue((me / "facts.md").is_file())
        self.assertEqual(people.list_people(self.root), ["amal-k", "me"])

    def test_opening_again_keeps_the_facts(self):
        folder, _ = people.open_person(self.root, "me")
        (folder / "facts.md").write_text("mine", encoding="utf-8")
        again, new = people.open_person(self.root, "ME")
        self.assertEqual((again, new), (folder, False))
        self.assertEqual((folder / "facts.md").read_text(encoding="utf-8"), "mine")

    def test_names_in_any_alphabet_and_never_outside_the_plan(self):
        self.assertEqual(people.folder_name("أمل"), "أمل")
        self.assertEqual(people.folder_name("../../etc"), "etc")
        for bad in ("", "..", "/", "con", "NUL", "deep-dives", "what-if"):
            with self.assertRaises(ValueError, msg=bad):
                people.folder_name(bad)

    def test_git_ignores_the_whole_plan(self):
        folder, _ = people.open_person(self.root, "me")
        self.assertEqual((self.root / ".gitignore").read_text(encoding="utf-8").split()[-1], "*")
        if not shutil.which("git"):
            self.skipTest("no git")
        repo = self.root.parent
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        out = subprocess.run(["git", "-C", str(repo), "status", "--porcelain", "-uall"],
                             capture_output=True, text=True, check=True).stdout
        self.assertEqual(out, "")
        self.assertTrue((folder / "facts.md").is_file())

    def test_an_older_gitignore_is_completed_not_replaced(self):
        self.root.mkdir()
        (self.root / ".gitignore").write_text("*\n!keep.md", encoding="utf-8")
        people.open_person(self.root, "me")
        people.open_person(self.root, "me")
        self.assertEqual((self.root / ".gitignore").read_text(encoding="utf-8").splitlines(), ["*", "!keep.md", "*"])

    def test_a_plan_of_an_older_version_is_named(self):
        self.root.mkdir()
        (self.root / "answers.json").write_text("{}", encoding="utf-8")
        (self.root / "deep-dives").mkdir()
        self.assertEqual(people.list_people(self.root), [])
        self.assertTrue(people.has_old_plan(self.root))
        self.assertTrue((self.root / ".gitignore").is_file(), "an old plan is hidden from git too")

    def test_command(self):

        spec = importlib.util.spec_from_file_location("wtm_cli", helpers.SCRIPTS / "wtm.py")
        cli = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cli)

        def run(*args):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = cli.main(["person", str(self.root), *args])
            return code, out.getvalue()

        self.assertIn("No person yet", run()[1])
        code, text = run("Amal")
        self.assertEqual(code, 0)
        self.assertIn("New folder", text)
        self.assertIn("already exists", run("amal")[1])
        self.assertIn("amal", run()[1])
        self.assertEqual(run("..")[0], 1)


class PrivacyTextTest(unittest.TestCase):
    def test_skill_saves_facts_at_once_and_shares_nothing(self):
        text = SKILL.read_text(encoding="utf-8")
        for part in ("references/privacy.md", "facts.md", "before your next question", "is not about the person named", "never open another person's",
                     "Nothing about a person leaves their folder"):
            self.assertIn(part, text)

    def test_privacy_rules(self):
        text = PRIVACY.read_text(encoding="utf-8")
        for part in ("web search", "commit", "memory", "Forget", "not encrypted", "company behind the assistant",
                     "only when they ask", "gets their own plan", "what-if"):
            self.assertIn(part, text)


class InstallTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.skills = pathlib.Path(tmp.name) / "skills"

    def test_copies_the_whole_skill_with_its_licence(self):
        target = install.install(self.skills)
        self.assertEqual(target, self.skills / "where-to-move")
        for name in ("SKILL.md", "LICENSE", "scripts/wtm.py", "data/countries.json", "references/privacy.md"):
            self.assertTrue((target / name).is_file(), name)
        self.assertEqual(list(target.rglob("__pycache__")), [])

    def test_an_update_drops_files_that_are_gone(self):
        target = install.install(self.skills)
        (target / "old.md").write_text("x", encoding="utf-8")
        install.install(self.skills)
        self.assertFalse((target / "old.md").exists())
        self.assertEqual([p.name for p in self.skills.iterdir()], ["where-to-move"])

    def test_never_replaces_something_else(self):
        other = self.skills / "where-to-move"
        other.mkdir(parents=True)
        (other / "notes.md").write_text("mine", encoding="utf-8")
        with self.assertRaises(ValueError):
            install.install(self.skills)
        self.assertEqual((other / "notes.md").read_text(encoding="utf-8"), "mine")

    def test_never_deletes_a_plan_saved_inside_the_skill(self):
        target = install.install(self.skills)
        plan = target / "scripts" / "relocation-plan"
        plan.mkdir()
        with self.assertRaises(ValueError):
            install.install(self.skills)
        self.assertTrue(plan.is_dir())

    def test_a_failed_swap_brings_the_old_version_back(self):
        target = install.install(self.skills)
        (target / "old.md").write_text("x", encoding="utf-8")
        rename = pathlib.Path.rename

        def fail_for_new(path, to):
            if path.name == "new":
                raise PermissionError("in use")
            return rename(path, to)

        with mock.patch.object(pathlib.Path, "rename", fail_for_new):
            with self.assertRaises(PermissionError):
                install.install(self.skills)
        self.assertTrue((target / "old.md").is_file())


class OpenToEveryAssistantTest(unittest.TestCase):
    def test_licence_travels_with_the_skill(self):
        self.assertEqual((helpers.SKILL_DIR / "LICENSE").read_text(encoding="utf-8"),
                         (helpers.REPO / "LICENSE").read_text(encoding="utf-8"))
        front = SKILL.read_text(encoding="utf-8").split("---")[1]
        self.assertIn("\nlicense: MIT", front)
        self.assertIn("\ncompatibility: ", front)

    def test_readme_names_the_assistants(self):
        text = (helpers.REPO / "README.md").read_text(encoding="utf-8")
        self.assertNotIn("skill for Claude", text)
        section = text.split("## Install", 1)[1].split("\n## ", 1)[0]
        for part in ("Codex", "Antigravity", "Gemini", "Cursor", "python3 -m tools.install", "~/.agents/skills"):
            self.assertIn(part, section)

    def test_every_file_is_small_enough_to_read_in_one_go(self):
        """Antigravity reads at most 800 lines or 45 KiB of a file."""
        for path in (SKILL, *(helpers.SKILL_DIR / "references").glob("*.md")):
            self.assertLess(path.stat().st_size, 45 * 1024, path.name)


if __name__ == "__main__":
    unittest.main()
