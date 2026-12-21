import json
import unittest

from tests import helpers

PLUGIN = helpers.REPO / ".claude-plugin" / "plugin.json"
MARKET = helpers.REPO / ".claude-plugin" / "marketplace.json"
README = helpers.REPO / "README.md"
SOURCES = helpers.SKILL_DIR / "data" / "SOURCES.md"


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
        self.assertEqual(entry["version"], plugin["version"])
        self.assertEqual(plugin["license"], "MIT")

    def test_readme(self):
        text = README.read_text(encoding="utf-8")
        self.assertIn("not legal", text.lower())
        self.assertIn("/plugin marketplace add YahiaAbusaif/where-to-move", text)
        self.assertIn("/plugin install where-to-move@where-to-move", text)

    def test_sources(self):
        text = SOURCES.read_text(encoding="utf-8")
        self.assertIn("passport-index-dataset", text)
        self.assertIn("MIT", text)


if __name__ == "__main__":
    unittest.main()
