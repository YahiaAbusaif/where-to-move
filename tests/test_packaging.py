import json
import re
import struct
import unittest

from tests import helpers

PLUGIN = helpers.REPO / ".claude-plugin" / "plugin.json"
MARKET = helpers.REPO / ".claude-plugin" / "marketplace.json"
README = helpers.REPO / "README.md"
SOURCES = helpers.SKILL_DIR / "data" / "SOURCES.md"
# The folders the project ships. Others may sit next to them: a plan of their own, an editor's or a virtual environment.
SHIPPED = (".claude-plugin", ".github", "docs", "skills", "tests", "tools")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


class PackagingTest(unittest.TestCase):
    def test_manifests_parse_and_match(self):
        plugin, market = load(PLUGIN), load(MARKET)
        self.assertEqual(plugin["name"], "where-to-move")
        self.assertEqual(market["name"], "where-to-move")
        entry = market["plugins"][0]
        self.assertEqual(entry["name"], "where-to-move")
        self.assertEqual(entry["source"], "./")
        self.assertRegex(plugin["version"], r"^\d+\.\d+\.\d+$")
        self.assertNotIn("version", entry, "Claude Code reads the version of plugin.json and ignores this one")
        self.assertEqual(plugin["license"], "MIT")
        self.assertTrue(market["description"])
        self.assertEqual(plugin["homepage"], "https://github.com/YahiaAbusaif/where-to-move#readme")

    def test_icon_is_a_square_png(self):
        icon = helpers.REPO / load(PLUGIN)["icon"]
        head = icon.read_bytes()[:24]
        self.assertEqual(head[:8], b"\x89PNG\r\n\x1a\n")
        width, height = struct.unpack(">II", head[16:24])
        self.assertEqual(width, height)
        self.assertTrue(512 <= width <= 2048, width)
        self.assertLess(icon.stat().st_size, 256 * 1024)

    def test_workflow_runs_the_commands_of_the_readme(self):
        workflow = (helpers.REPO / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
        section = README.read_text(encoding="utf-8").split("## Run the tests", 1)[1].split("\n## ", 1)[0]
        commands = re.findall(r"^python3 (.+)$", section, re.M)
        self.assertEqual(len(commands), 5)
        for command in commands:
            self.assertIn(f"python {command}", workflow)
        for part in ("ubuntu-latest", "windows-latest", '"3.9"', "contents: read"):
            self.assertIn(part, workflow)
        self.assertNotIn("secrets", workflow)

    def test_readme(self):
        text = README.read_text(encoding="utf-8")
        self.assertIn("not legal", text.lower())
        self.assertIn("/plugin marketplace add YahiaAbusaif/where-to-move", text)
        self.assertIn("/plugin install where-to-move@where-to-move", text)
        for command in ("marketplace add YahiaAbusaif/where-to-move", "install where-to-move@where-to-move",
                        "update where-to-move@where-to-move"):
            self.assertIn(f"claude plugin {command}", text)

    def test_readme_is_short_and_in_order(self):
        text = README.read_text(encoding="utf-8")
        self.assertLess(len(text.splitlines()), 275)
        headings = re.findall(r"^## (.+)$", text, re.M)
        self.assertEqual(headings, [
            "What it does", "How it helps you", "Four profiles for a quick start", "Studying abroad", "Install", "Your first run", "Your private data", "Send back what you learned", "How fresh the data is", "How to refresh it",
            "Map of the files", "Run the tests", "Sources and licences",
            "Limits"])

    def test_readme_says_what_sending_back_shows(self):
        section = README.read_text(encoding="utf-8").split("## Send back what you learned", 1)[1].split("\n## ", 1)[0]
        for part in ("GitHub name", "guess", "leave out", "pull request", "issue", "MIT", "contributing.md", "never"):
            self.assertIn(part, section)

    def test_readme_names_what_a_stranger_needs(self):
        text = README.read_text(encoding="utf-8")
        for part in ("skills/where-to-move/data/STATUS.md", "data/provenance/", "python3 -m tools.refresh",
                     "--dry-run", "--only", "maintaining-data.md", "refreshing-a-country.md",
                     "python3 -m unittest discover -s tests -t .", "`python` on Windows", "repo root",
                     "Quick start", "Full setup", "your own words", "Tier C", "not checked today",
                     "read by an AI", "not legal"):
            self.assertIn(part, text)
        self.assertNotIn("10 short question screens", text)

    def test_readme_maps_every_folder(self):
        section = README.read_text(encoding="utf-8").split("## Map of the files", 1)[1].split("\n## ", 1)[0]
        skill = helpers.SKILL_DIR
        tops = [helpers.REPO / name for name in SHIPPED]
        folders = tops + [p for d in (skill, skill / "scripts", skill / "data", helpers.REPO / "tools")
                          for p in d.iterdir() if p.is_dir() and p.name != "__pycache__"]
        self.assertGreater(len(folders), 8)
        for folder in folders:
            self.assertIn(f"{folder.relative_to(helpers.REPO).as_posix()}/", section)

    def test_readme_example_run_says_when_and_from_whom(self):
        """The rows are a copy of one run. A data refresh changes the numbers, so the date and version are named."""
        section = README.read_text(encoding="utf-8").split("## Four profiles", 1)[1].split("\n## ", 1)[0]
        self.assertRegex(section, r"Run on \d{4}-\d{2}-\d{2} with version \d+\.\d+\.\d+")
        fixture = re.search(r"tests/fixtures/personas/\w+\.json", section).group(0)
        self.assertTrue((helpers.REPO / fixture).is_file())
        self.assertIn("fictional", section)

    def test_readme_shows_every_profile(self):
        section = README.read_text(encoding="utf-8").split("## Four profiles", 1)[1].split("\n## ", 1)[0]
        for name, profile in load(helpers.SKILL_DIR / "data" / "personas.json").items():
            if name == "student":
                continue  # it is not offered at the start, the README has a part of its own for it
            self.assertIn(f"| **{profile['label']}** |", section)

    def test_readme_study_section(self):
        """The counts are the ones of the data, and the run says when and from whom."""
        section = README.read_text(encoding="utf-8").split("## Studying abroad", 1)[1].split("\n## ", 1)[0]
        data = helpers.SKILL_DIR / "data"
        universities = load(data / "universities.json")["universities"]
        self.assertIn(f"{len(load(data / 'study.json')['countries'])} countries", section)
        self.assertIn(f"{len(load(data / 'scholarships.json'))} scholarship", section)
        self.assertIn(f"{len(universities):,} universities in {len({row[1] for row in universities})} countries", section)
        self.assertRegex(section, r"un on \d{4}-\d{2}-\d{2} with version \d+\.\d+\.\d+")
        self.assertIn("fictional", section)
        self.assertIn("Leiden", section)
        self.assertIn("PhD", section)
        self.assertTrue((helpers.REPO / re.search(r"tests/fixtures/personas_study/", section).group(0)).is_dir())

    def test_every_relative_link_resolves(self):
        pages = [README, *sorted((helpers.SKILL_DIR / "references").glob("*.md"))]
        seen = 0
        for page in pages:
            for link in re.findall(r"\]\(([^)\s]+)\)", page.read_text(encoding="utf-8")):
                if re.match(r"[a-z]+:|#", link):
                    continue
                seen += 1
                self.assertTrue((page.parent / link.split("#")[0]).exists(), f"{page.name}: {link}")
        self.assertGreater(seen, 3)

    def test_sources(self):
        text = SOURCES.read_text(encoding="utf-8")
        self.assertIn("passport-index-dataset", text)
        self.assertIn("MIT", text)

    def test_visa_table_names_both_authors(self):
        licence = (SOURCES.parent / "LICENSE-passport-index.txt").read_text(encoding="utf-8")
        self.assertIn("Copyright (c) 2019 Ilya Ilyankou", licence)
        self.assertIn("Copyright (c) 2026 imorte", licence)
        for page in (README, SOURCES):
            text = page.read_text(encoding="utf-8")
            self.assertIn("Passport Index", text)
            self.assertIn("842d43c", text)
            self.assertNotIn("MIT licensed by its authors", text)


if __name__ == "__main__":
    unittest.main()
