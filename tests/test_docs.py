import re
import unittest

from tests import helpers
from wtm.constants import CATEGORY_KEYS

SKILL = helpers.SKILL_DIR / "SKILL.md"
REFS = helpers.SKILL_DIR / "references"
REQUIRED_REFS = (
    "intake-questions.md",
    "categories-and-scoring.md",
    "reality-checks.md",
    "source-rules.md",
    "route-screen.md",
    "deep-dive-template.md",
    "recommendation-template.md",
    "maintaining-data.md",
)


def parse_frontmatter(path):
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not match:
        return {}
    fields = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    return fields


class DocsTest(unittest.TestCase):
    def test_frontmatter(self):
        fm = parse_frontmatter(SKILL)
        self.assertEqual(fm.get("name"), "where-to-move")
        self.assertTrue(fm.get("description"))
        self.assertLessEqual(len(fm["description"]), 1024)

    def test_skill_md_is_short(self):
        self.assertLessEqual(len(SKILL.read_text(encoding="utf-8").splitlines()), 300)

    def test_required_references_exist(self):
        for name in REQUIRED_REFS:
            self.assertTrue((REFS / name).exists(), name)

    def test_every_named_reference_exists(self):
        for name in re.findall(r"references/([\w-]+\.md)", SKILL.read_text(encoding="utf-8")):
            self.assertTrue((REFS / name).exists(), name)

    def test_category_keys_documented(self):
        for f in ("categories-and-scoring.md", "intake-questions.md"):
            text = (REFS / f).read_text(encoding="utf-8")
            for key in CATEGORY_KEYS:
                self.assertIn(f"`{key}`", text, f"{key} in {f}")

    def test_no_question_has_more_than_4_options(self):
        text = (REFS / "intake-questions.md").read_text(encoding="utf-8")
        options_lines = [l for l in text.splitlines() if l.strip().startswith("Options:")]
        self.assertGreater(len(options_lines), 10)
        for line in options_lines:
            self.assertLessEqual(len(line.split("·")), 4, line)

    def test_skill_says_not_legal_advice(self):
        self.assertIn("not legal", SKILL.read_text(encoding="utf-8").lower())

    def test_skill_names_both_python_commands(self):
        text = SKILL.read_text(encoding="utf-8")
        self.assertIn("python3", text)
        self.assertIn("`python` on Windows", text)

    def test_skill_says_exact_figure_clears_band_max_at_any_stage(self):
        text = SKILL.read_text(encoding="utf-8")
        self.assertIn("at any stage", text)
        self.assertIn("`*_band_max` to null", text)

    def test_skill_forbids_writing_facts_into_skill_data(self):
        self.assertIn("Never write facts into the skill's `data/` folder", SKILL.read_text(encoding="utf-8"))

    def test_skill_explains_kept_countries(self):
        text = SKILL.read_text(encoding="utf-8")
        self.assertIn("kept_countries", text)
        self.assertIn("kept-by-you", text)

    def test_scoring_reference_names_new_flags(self):
        text = (REFS / "categories-and-scoring.md").read_text(encoding="utf-8")
        self.assertIn("family-route", text)
        self.assertIn("kept-by-you", text)

    def test_reality_checks_do_not_rank_before_weights_or_overwrite_weights(self):
        text = (REFS / "reality-checks.md").read_text(encoding="utf-8")
        self.assertIn("no weights yet", text)
        self.assertIn("re-apply", text)

    def test_skill_md_names_new_flags(self):
        for flag in ("old-data", "shared-90-180"):
            self.assertIn(flag, SKILL.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
