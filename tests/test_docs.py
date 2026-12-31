import ast
import json
import re
import subprocess
import sys
import unittest

from tests import helpers
from tools.common import RESEARCHED_KEYS
from wtm.contribute import PUBLIC_FACTS, validate_country_facts
from wtm import data
from wtm.constants import CATEGORY_KEYS, STUDY_CHOICES, STUDY_KEYS, STUDY_SPECS
from wtm.persona import build_answers
from wtm.study import STUDY_FLAGS
from wtm.study_data import validate_study_facts
from wtm.validate import WHY_MOVE, validate_answers, validate_live_costs

SKILL = helpers.SKILL_DIR / "SKILL.md"
REFS = helpers.SKILL_DIR / "references"
REQUIRED_REFS = (
    "intake-questions.md",
    "categories-and-scoring.md",
    "reality-checks.md",
    "source-rules.md",
    "route-screen.md",
    "live-costs.md",
    "deep-dive-template.md",
    "recommendation-template.md",
    "maintaining-data.md",
    "refreshing-a-country.md",
    "study-abroad.md",
    "study-search.md",
    "contributing.md",
)


# Kebab-case strings in the engine that are not flags.
NOT_FLAGS = {"e-visa", "utf-8", "utf-8-sig", "custom", "services", "deep-dives", "what-if"}
FLAG_SHAPE = re.compile(r"[a-z]+(-[a-z0-9]+)+(:\S*)?|[a-z]+:<x>")
WAYS = "Options: Quick start with a profile · Full setup · Tell me in your own words"


def engine_flags():
    """The name of every flag in the engine's source: the part before the colon."""
    names = set()
    for path in sorted((helpers.SKILL_DIR / "scripts" / "wtm").glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        inside = {id(v) for n in ast.walk(tree) if isinstance(n, ast.JoinedStr) for v in n.values}
        for node in ast.walk(tree):
            if isinstance(node, ast.JoinedStr):
                text = "".join(v.value if isinstance(v, ast.Constant) else "<x>" for v in node.values)
            elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in inside:
                text = node.value
            else:
                continue
            if FLAG_SHAPE.fullmatch(text):
                names.add(text.split(":")[0])
    return names - NOT_FLAGS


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

    def test_intake_asks_about_justice_and_health_costs(self):
        text = (REFS / "intake-questions.md").read_text(encoding="utf-8")
        self.assertIn("Options: Low corruption · The same law for everyone, rich or poor · Freedom to speak\n", text)
        self.assertIn("Do the health costs you pay yourself matter?", text)
        self.assertIn("does not mean free care", text)
        for key in ("`justice`", "`health_costs`", "`corruption`", "`same_law`", "`speech`"):
            self.assertIn(key, text)

    def test_family_question_offers_single_parents(self):
        text = (REFS / "intake-questions.md").read_text(encoding="utf-8")
        self.assertIn("Options: Single · Married, no children · Married with children · "
                      "Single with children\n", text)
        self.assertIn("`single_children`", text)
        self.assertIn("1.6", (REFS / "categories-and-scoring.md").read_text(encoding="utf-8"))

    def test_importance_can_be_answered_in_one_message(self):
        text = (REFS / "intake-questions.md").read_text(encoding="utf-8")
        self.assertIn("`must 9, 13 · very 4, 6 · no 10, 11`", text)
        for number, key in enumerate(CATEGORY_KEYS, 1):
            self.assertRegex(text, rf"(?m)^{number}\. [^\n]*\(`{key}`\)$")

    def test_the_number_of_categories_is_said_right(self):
        """A new category changes each of these lines."""
        for path, lines in ((SKILL, 2), (REFS / "intake-questions.md", 2)):
            said = re.findall(r"(\d+) (?:categories|topics)\b", path.read_text(encoding="utf-8"))
            self.assertEqual(said, [str(len(CATEGORY_KEYS))] * lines, path.name)

    def test_intake_asks_about_family_citizenship(self):
        text = (REFS / "intake-questions.md").read_text(encoding="utf-8")
        self.assertIn("Options: A child born there is a citizen · My children get it with me · "
                      "My wife gets it · My husband gets it\n", text)
        for key in ("`family_citizenship`", "`birth`", "`children`", "`wife`", "`husband`"):
            self.assertIn(key, text)

    def test_intake_asks_about_the_home_country_and_rent(self):
        text = (REFS / "intake-questions.md").read_text(encoding="utf-8")
        self.assertIn("Options: Safer than now · About the same or safer · A little less safe is fine · "
                      "A fixed limit\n", text)
        self.assertIn("Options: Under 300 · 300 to 800 · Over 800 · I pay no rent\n", text)
        self.assertIn("Values: 200, 550, 1200, null.", text)
        for key in ("`reference_country`", "`safety_limit`", "`rent_now_usd`", "`safer`", "`same`",
                    "`less_ok`", "`fixed`"):
            self.assertIn(key, text)

    def test_skill_explains_comparison_and_the_wording_rule(self):
        text = SKILL.read_text(encoding="utf-8")
        rules = text.split("## Ground rules", 1)[1].split("## Questions", 1)[0]
        self.assertIn("cheap, expensive, safe, dangerous, strong or weak", rules)
        self.assertIn("| `comparison.md` |", text)
        self.assertIn('wtm.py" compare relocation-plan', text)
        stage = next(line for line in text.splitlines() if line.startswith("- **Stage 5:**"))
        self.assertIn("`compare`", stage)
        self.assertIn("`rent_now_usd`", stage)

    def test_templates_use_the_comparison(self):
        for name in ("recommendation-template.md", "deep-dive-template.md"):
            self.assertIn("comparison.md", (REFS / name).read_text(encoding="utf-8"), name)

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

    def test_every_flag_is_explained(self):
        flags = engine_flags()
        # Guards the collector: one flag of each way the engine writes them.
        self.assertLessEqual({"missing", "stale", "over-budget", "near-threshold", "route-funds", "no-gain",
                              "not-above-home", "family-route", "unknown-family-citizenship"}, flags)
        study = {flag.split(":")[0] for flag in STUDY_FLAGS} - {"partial"}
        self.assertLessEqual(study, flags)
        abroad = (REFS / "study-abroad.md").read_text(encoding="utf-8")
        for flag in STUDY_FLAGS:
            self.assertIn(f"`{flag}`", abroad)
        for path in (SKILL, REFS / "categories-and-scoring.md"):
            text = path.read_text(encoding="utf-8")
            for flag in sorted(flags - study):
                self.assertRegex(text, f"`{flag}(:[^`]*)?`", f"{flag} in {path.name}")
            self.assertIn("free-movement.json", text, path.name)

    def test_every_command_is_in_skill_md(self):
        script = helpers.SKILL_DIR / "scripts" / "wtm.py"
        shown = subprocess.run([sys.executable, "-B", str(script), "--help"], capture_output=True,
                               text=True, check=True).stdout
        commands = re.search(r"\{([a-z,-]+)\}", shown).group(1).split(",")
        self.assertIn("rarity", commands)
        text = SKILL.read_text(encoding="utf-8")
        for command in commands:
            self.assertIn(f'wtm.py" {command}', text)

    def test_the_first_question_offers_three_ways(self):
        for path in (SKILL, REFS / "intake-questions.md"):
            text = path.read_text(encoding="utf-8")
            first = next(l.strip() for l in text.splitlines() if l.strip().startswith("Options:"))
            self.assertEqual(first, WAYS, path.name)
            self.assertNotIn("(recommended)", text.lower(), path.name)

    def test_investing_is_asked_in_all_three_ways(self):
        text = (REFS / "intake-questions.md").read_text(encoding="utf-8")
        full = text.split("## Screen 3", 1)[1].split("\n## ", 1)[0]
        self.assertIn("Would you put savings into a business, property or deposit there to get residence?", full)
        self.assertIn("Options: Yes · No · Only if nothing else fits\n", full)
        self.assertGreater(full.index("`invest`"), full.index("`savings_usd`"))
        for heading in ("## Quick start", "## Tell me in your own words", "## Continuing from a quick start"):
            self.assertIn("`invest`", text.split(heading, 1)[1].split("\n## ", 1)[0], heading)
        for part in ("`invest`", "`investor-only`"):
            self.assertIn(part, (REFS / "categories-and-scoring.md").read_text(encoding="utf-8"))

    def test_moving_back_is_asked_in_all_three_ways(self):
        text = (REFS / "intake-questions.md").read_text(encoding="utf-8")
        screen = text.split("## Screen 1", 1)[1].split("\n## ", 1)[0]
        self.assertIn("Is moving back to <passport country> an option?", screen)
        self.assertIn("Options: Yes · No\n", screen)
        self.assertIn("`blacklist`", screen)
        self.assertIn("one question", screen)
        for heading in ("## Quick start", "## Tell me in your own words", "## Continuing from a quick start"):
            self.assertIn("moving back", text.split(heading, 1)[1].split("\n## ", 1)[0], heading)
        self.assertIn("moving back", SKILL.read_text(encoding="utf-8"))

    def test_what_a_passport_changes_is_said(self):
        skill = SKILL.read_text(encoding="utf-8")
        result = skill.split("## Showing a result", 1)[1].split("## After the ranking")[0]
        self.assertIn("A country whose passport they hold has no family rows", result)
        self.assertIn("`naturalization_years`", skill)
        self.assertIn("`naturalization_years`", (REFS / "deep-dive-template.md").read_text(encoding="utf-8"))
        spain = data.load_countries(helpers.SKILL_DIR / "data" / "countries.json")["ES"]["facts"][
            "naturalization_years"]
        self.assertEqual(spain["value"], 10)
        self.assertIn("2 years for Latin American", spain["source"])
        self.assertIn("Spain (2 for Latin Americans and Filipinos)", skill)

    def test_the_assumed_age_is_always_named(self):
        result = SKILL.read_text(encoding="utf-8").split("## Showing a result", 1)[1].split("## After the ranking")[0]
        line = next(l for l in result.splitlines() if "`Assumed:`" in l)
        self.assertIn('Always name the age: "60 or older, routes with a minimum age count"', line)

    def test_quick_start_offers_the_profiles_and_asks_spending_without_income(self):
        text = (REFS / "intake-questions.md").read_text(encoding="utf-8")
        self.assertIn("Options: Early career or student · Family with children · Retired on savings · "
                      "Remote worker\n", text)
        self.assertIn("how much can you spend a month", text)

    def test_deep_dive_covers_how_the_law_treats_foreigners(self):
        text = (REFS / "deep-dive-template.md").read_text(encoding="utf-8")
        self.assertIn("## How foreigners are treated by the law", text)

    def test_rarity_runs_before_the_weights(self):
        text = SKILL.read_text(encoding="utf-8")
        stage = next(line for line in text.splitlines() if line.startswith("| 2 |"))
        self.assertIn("`rarity`", stage)
        self.assertIn("`rarity.md`", text)

    def test_scoring_reference_names_every_reason_for_moving(self):
        text = (REFS / "categories-and-scoring.md").read_text(encoding="utf-8")
        for reason in WHY_MOVE:
            self.assertIn(f"`{reason}`", text, reason)

    def test_intake_leaves_residence_and_citizenship_out_of_short_visits(self):
        text = (REFS / "intake-questions.md").read_text(encoding="utf-8")
        self.assertIn("When `stay` is `short_visits`, do not ask about `residence` and `citizenship`", text)
        self.assertNotIn("uses `stay`", text)

    def test_intake_asks_how_long_each_visit_is(self):
        text = (REFS / "intake-questions.md").read_text(encoding="utf-8")
        self.assertIn("`visit_days`", text)
        self.assertIn("Options: Up to 2 weeks · 1 month · 2 months · 3 months", text)
        self.assertIn("Values: 14, 30, 60, 90.", text)

    def test_reality_checks_count_with_rarity_and_keep_changed_weights(self):
        text = (REFS / "reality-checks.md").read_text(encoding="utf-8")
        self.assertIn("`rarity`", text)
        self.assertIn("re-apply", text)

    def test_skill_md_names_new_flags(self):
        for flag in ("old-data", "shared-90-180"):
            self.assertIn(flag, SKILL.read_text(encoding="utf-8"))

    def test_rubric_documents_every_researched_key_and_the_tools(self):
        text = (REFS / "research-rubric.md").read_text(encoding="utf-8")
        for key in sorted(RESEARCHED_KEYS):
            self.assertIn(f"`{key}`", text, key)
        for key in STUDY_SPECS:
            self.assertIn(f"- `{key}`:", text, key)
        self.assertIn("tools.merge_facts", text)
        self.assertIn("tools.merge_study", text)
        self.assertIn("tools.coverage", text)

    def test_rubric_tiers_and_direct_grants_match_the_data(self):
        text = (REFS / "research-rubric.md").read_text(encoding="utf-8")
        entry = {k: line for k, line in re.findall(r"^- `(\w+)`: (.+)$", text, re.M)}
        for key in ("climate", "coast", "mountains", "conflict_risk"):
            self.assertIn("tier c", entry[key].lower(), key)
        self.assertIn("highest point", entry["mountains"])
        self.assertIn("0 only when a direct grant is open to ordinary applicants", entry["pr_years"])
        self.assertIn("Null when the only path is a narrow one", entry["pr_years"])

    def test_sources_md_does_not_call_general_knowledge_tier_b(self):
        text = (helpers.SKILL_DIR / "data" / "SOURCES.md").read_text(encoding="utf-8")
        self.assertNotIn("marked tier B", text)
        self.assertIn("List_of_elevation_extremes_by_country", text)

    def test_changing_a_fact_drops_it_first(self):
        maintaining = (REFS / "maintaining-data.md").read_text(encoding="utf-8")
        supplements = (REFS / "research-rubric.md").read_text(encoding="utf-8").split("## Supplements", 1)[1]
        for text in (maintaining, supplements):
            self.assertRegex(text, r"python3? -m tools\.drop_facts")
        self.assertIn("## Refresh free movement", maintaining)

    def test_sources_md_names_free_movement_and_the_new_limits(self):
        text = (helpers.SKILL_DIR / "data" / "SOURCES.md").read_text(encoding="utf-8")
        self.assertIn("`free-movement.json`", text)
        limits = text.split("## Limits", 1)[1]
        for part in ("PW", "LI", "HK, SG and MO", "Supplements"):
            self.assertIn(part, limits)

    def test_maintaining_data_names_every_refresh_module(self):
        text = (REFS / "maintaining-data.md").read_text(encoding="utf-8")
        for module in ("wikidata", "worldbank", "oecd", "owid", "globalcit"):
            self.assertIn(f"tools.importers.{module}", text)
        self.assertIn("tools.bands", text)

    def test_maintaining_data_is_accurate_about_old_data_and_data_year(self):
        text = (REFS / "maintaining-data.md").read_text(encoding="utf-8")
        self.assertNotIn("can list both", text)
        self.assertNotIn("Put the data year in the source", text)

    def test_intake_asks_again_above_the_top_money_bands(self):
        text = (REFS / "intake-questions.md").read_text(encoding="utf-8")
        for options, values in (
            ("None · Under 1,500 · 1,500 to 3,000 · Over 3,000", "0 / 0, 1000 / 1500, 1500 / 3000"),
            ("3,000 to 5,000 · 5,000 to 8,000 · 8,000 to 15,000 · Over 15,000",
             "3000 / 5000, 5000 / 8000, 8000 / 15000"),
            ("15,000 to 45,000 · Over 45,000", "15000 / 45000, 45000 / 1000000"),
            ("250,000 to 500,000 · 500,000 to 1,000,000 · 1,000,000 to 3,000,000 · Over 3,000,000",
             "250000 / 500000, 500000 / 1000000, 1000000 / 3000000, 3000000 / 1000000000"),
        ):
            self.assertIn(f"Options: {options}\n", text)
            self.assertIn(f"Values: {values}", text)
        for follow in ("3,000", "15,000", "250,000"):
            self.assertIn(f'- Only after "Over {follow}":', text)
        self.assertIn("Values: 0 / 10000, 10000 / 50000, 50000 / 250000, 250000 / 1000000000.", text)

    def test_every_command_for_refreshing_a_country_exists(self):
        text = (REFS / "refreshing-a-country.md").read_text(encoding="utf-8")
        modules = re.findall(r"python3 -m ([\w.]+)([^`\n]*)", text)
        self.assertEqual({m for m, _ in modules}, {f"tools.{n}" for n in (
            "refresh", "drop_facts", "merge_facts", "merge_study", "coverage", "status")})
        for module, args in modules:
            source = (helpers.REPO / (module.replace(".", "/") + ".py")).read_text(encoding="utf-8")
            for flag in re.findall(r"--[\w-]+", args):
                self.assertIn(f'"{flag}"', source, f"{flag} of {module}")
        scripts = re.findall(r"python3 (\S+\.py) ([\w-]+)", text)
        self.assertEqual([c for _, c in scripts], ["check-data"])
        for path, command in scripts:
            self.assertIn(f'"{command}"', (helpers.REPO / path).read_text(encoding="utf-8"))

    def test_refreshing_a_country_is_short_and_says_what_is_not_allowed(self):
        text = (REFS / "refreshing-a-country.md").read_text(encoding="utf-8")
        self.assertLess(len(text.splitlines()), 80)
        for rule in ("page you read in this session", "general knowledge for a law",
                     "edit `countries.json` by hand"):
            self.assertIn(rule, text)

    def test_maintaining_data_names_the_refresh_command(self):
        text = (REFS / "maintaining-data.md").read_text(encoding="utf-8")
        for part in ("python3 -m tools.refresh", "--dry-run", "--only", "not renewed",
                     "refreshing-a-country.md"):
            self.assertIn(part, text)

    def test_refresh_commands_say_where_and_with_which_python(self):
        for name in ("maintaining-data.md", "refreshing-a-country.md"):
            text = (REFS / name).read_text(encoding="utf-8")
            self.assertNotRegex(text, r"python (-m|-c|skills/)", name)
        maintaining = (REFS / "maintaining-data.md").read_text(encoding="utf-8")
        parts = maintaining.split("```")
        lead_ins = [parts[i - 1][-500:] for i in range(1, len(parts), 2)]
        lead_ins.append(maintaining.split("## Yearly refresh", 1)[1].split("\n1. ", 1)[0])
        country = (REFS / "refreshing-a-country.md").read_text(encoding="utf-8")
        lead_ins.append(country.split("## Paste this", 1)[0])
        lead_ins.append(country.split("\n1. python3", 1)[0][-300:])
        self.assertEqual(len(lead_ins), 10)
        for lead_in in lead_ins:
            self.assertIn("repo root", lead_in)
            self.assertIn("`python` on Windows", lead_in)

    def test_small_points_of_the_first_review(self):
        skill = SKILL.read_text(encoding="utf-8")
        checks = (REFS / "reality-checks.md").read_text(encoding="utf-8")
        intake = (REFS / "intake-questions.md").read_text(encoding="utf-8")
        dive = (REFS / "deep-dive-template.md").read_text(encoding="utf-8")
        self.assertNotIn("(every quick start)", checks)
        self.assertIn("First question of a new workspace", skill)
        self.assertIn("10 to 21 short choices", skill)
        self.assertNotIn("7 to 17 short choices", skill)
        self.assertIn("missing or null", skill)
        self.assertIn("never for repeated visits", intake)
        continuing = intake.split("## Continuing from a quick start", 1)[1]
        self.assertIn("re-apply", continuing)
        self.assertIn("`reference_country`", continuing)
        self.assertIn("exception to the tier A rule", dive)
        self.assertIn("not about the list", checks)

    def test_skill_md_stays_under_200_lines(self):
        self.assertLess(len(SKILL.read_text(encoding="utf-8").splitlines()), 200)

    def test_the_texts_use_what_the_engine_now_prints(self):
        skill = SKILL.read_text(encoding="utf-8")
        checks = (REFS / "reality-checks.md").read_text(encoding="utf-8")
        for heading in ("Within your budget", "Way in"):
            self.assertIn(heading, skill)
        for heading in ("Within your budget", "What would fill the list", "still left out"):
            self.assertIn(heading, checks)
        self.assertIn("not checked today", skill)

    def test_the_result_is_short_and_says_what_is_not_known(self):
        skill = SKILL.read_text(encoding="utf-8")
        for part in ("The rest is in ranking.md. Ask me why any country is in or out", "At most two notes", "at most 5 rows",
                     "what the data does not know", "whether their licence or diploma is accepted",
                     "also when it is met", "a single person's average with rent", "what they can spend today",
                     "has not done it", "say whether theirs is named"):
            self.assertIn(part, skill)
        self.assertNotIn("today's income", skill)

    def test_the_lifestyle_and_the_date_are_asked(self):
        text = (REFS / "intake-questions.md").read_text(encoding="utf-8")
        full = text.split("## Screen 5", 1)[1].split("\n## ", 1)[0]
        for question, options in (
                ("Where would you live?", "A shared room · My own room in a shared flat · My own flat"),
                ("Which kind of area?", "The lowest rent, also when it is basic · An ordinary area · A modern area"),
                ("How do you eat?", "I cook most days · About half and half · Mostly out or delivered"),
                ("How do you get around?", "Public transport · Taxis and ride apps · My own car"),
                ("Is this how you want to live there, or would you give some of it up?",
                 "I want to keep it · I would give up some of it · I will live on as little as needed"),
                ("When do you want to have moved?",
                 "Within 3 months · Within 6 months · Within a year · Open, whatever is easier"),
                ("What if it takes longer?", "The date is fixed · I would wait for a better option")):
            asked = full.split(question, 1)[1].split("Options: ", 1)[1].splitlines()[0]
            self.assertEqual(asked, options, question)
        for key in ("`lifestyle.housing`", "`lifestyle.area`", "`lifestyle.food`", "`lifestyle.transport`",
                    "`lifestyle.flex`", "`lifestyle.flex_on`", "`move_by`", "`date_fixed`", "`date_reason`"):
            self.assertIn(key, full)
        self.assertIn("The same as now", full)
        for heading in ("## Quick start", "## Tell me in your own words", "## Continuing from a quick start"):
            part = text.split(heading, 1)[1].split("\n## ", 1)[0]
            for key in ("`lifestyle.housing`", "`lifestyle.flex`", "`move_by`", "`date_fixed`"):
                self.assertIn(key, part, heading)

    def test_the_answers_shape_is_accepted(self):
        text = (REFS / "intake-questions.md").read_text(encoding="utf-8").split("## The answers.json shape", 1)[1]
        shape = json.loads(text.split("```json", 1)[1].split("```", 1)[0])
        countries = data.load_countries(helpers.SKILL_DIR / "data" / "countries.json")
        self.assertEqual(validate_answers(shape, countries), [])
        for key in ("lifestyle", "move_by", "date_fixed", "date_reason", "too_late"):
            self.assertIn(key, shape)

    def test_the_study_path_asks_every_question(self):
        text = (REFS / "study-abroad.md").read_text(encoding="utf-8")
        questions = text.split("## Questions", 1)[1].split("\n## ", 1)[0]
        for key in STUDY_KEYS:
            self.assertIn(f"`study.{key}`", questions)
        for key in ("budget_usd", "savings_usd", "languages", "date_fixed", "lifestyle.housing"):
            self.assertIn(f"`{key}`", questions)
        for choices in STUDY_CHOICES.values():
            for value in choices:
                self.assertIn(f"`{value}`", questions)
        options = [line for line in questions.splitlines() if line.strip().startswith("Options:")]
        self.assertEqual(len(options), 9)
        for line in options:
            self.assertLessEqual(len(line.split("·")), 4, line)
        self.assertIn("Options: Getting a scholarship · Staying within a small budget · The level of the university · "
                      "A good university and a good life\n", questions)
        first = questions.split("**Screen 2", 1)[0]
        for key in ("`study.lead`", "`study.then`", "`languages`", "`study.language_tests`"):
            self.assertIn(key, first)

    def test_the_study_answers_are_accepted(self):
        text = (REFS / "study-abroad.md").read_text(encoding="utf-8")
        written = json.loads(text.split("```json", 1)[1].split("```", 1)[0])
        countries = data.load_countries(helpers.SKILL_DIR / "data" / "countries.json")
        profiles = data.load_json(helpers.SKILL_DIR / "data" / "personas.json")
        answers = build_answers("student", written, profiles)[0]
        self.assertEqual(validate_answers(answers, countries), [])

    def test_the_study_path_opens_without_a_question_for_others(self):
        skill, intake = SKILL.read_text(encoding="utf-8"), (REFS / "intake-questions.md").read_text(encoding="utf-8")
        for name in ("study-abroad.md", "study-search.md"):
            self.assertIn(f"`references/{name}`", skill)
        for word in ("study abroad", "scholarship", "bachelor's", "master's"):
            self.assertIn(word, skill.split("---", 2)[1])
        self.assertEqual(intake.count("study-abroad.md"), 2)
        for word in ("scholarship", "degree", "tuition", "university"):
            self.assertNotIn(word, intake.lower())

    def test_somebody_who_looks_for_work_hears_nothing_about_study(self):
        """A test conversation told a job seeker about the right to work while studying."""
        for path in (SKILL, REFS / "route-screen.md"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn('With "Work first", the study', text)
            for line in text.splitlines():
                if "during study" in line or "while studying" in line:
                    self.assertIn("`income_source` is `student`", line, path.name)

    def test_nothing_promises_a_result_to_a_student(self):
        for path in (SKILL, *REFS.glob("*.md")):
            self.assertNotIn("you will get", path.read_text(encoding="utf-8").lower(), path.name)

    def test_the_study_search_and_what_follows_it(self):
        search = (REFS / "study-search.md").read_text(encoding="utf-8")
        steps = [search.index(f"## {n}. {name}") for n, name in enumerate(
            ("Scholarships", "Student permit", "Programmes", "Related fields", "Recognition"), 1)]
        self.assertEqual(steps, sorted(steps))
        for part in ("`study-options.md`", "`study-facts.json`", "`route_failed`", "`removed.md`", "meets",
                     "does not meet", "not known", "## Dates"):
            self.assertIn(part, search)
        for value in STUDY_CHOICES["lead"]:
            self.assertIn(f"`{value}`", search)
        for name in ("route-screen.md", "recommendation-template.md", "deep-dive-template.md"):
            self.assertIn("`study-options.md`", (REFS / name).read_text(encoding="utf-8"), name)
        self.assertIn("never grades", (REFS / "privacy.md").read_text(encoding="utf-8"))

    def test_the_example_of_study_facts_is_accepted(self):
        text = (REFS / "study-abroad.md").read_text(encoding="utf-8").split("## A country that is not covered", 1)[1]
        facts = json.loads(text.split("```json", 1)[1].split("```", 1)[0])
        countries = data.load_countries(helpers.SKILL_DIR / "data" / "countries.json")
        languages = data.load_json(helpers.SKILL_DIR / "data" / "languages.json")
        self.assertEqual(validate_study_facts(facts, {}, countries, languages), [])

    def test_the_route_screen_counts_the_time(self):
        text = (REFS / "route-screen.md").read_text(encoding="utf-8")
        for part in ("## Time", "| Time |", "**in time**", "**tight**", "**too late**", "**not known**", "`too_late`",
                     "never guess", "## Later"):
            self.assertIn(part, text)
        for name in ("deep-dive-template.md", "recommendation-template.md"):
            self.assertIn("`too-late`", (REFS / name).read_text(encoding="utf-8"), name)
        recommend = (REFS / "recommendation-template.md").read_text(encoding="utf-8")
        for part in ("## Calendar", "Latest day", "Second plan"):
            self.assertIn(part, recommend)

    def test_countries_the_route_screen_skips_can_still_be_the_pick(self):
        for name in ("deep-dive-template.md", "recommendation-template.md"):
            text = (REFS / name).read_text(encoding="utf-8")
            self.assertIn("repeated visits and a passport they hold need no pass", text, name)

    def test_live_costs_are_for_this_way_of_living(self):
        text = (REFS / "live-costs.md").read_text(encoding="utf-8")
        for part in ("living-costs.md", "live-costs.json", "20%", "first 5", "whole household", "never used for a flat",
                     "never the person's budget", "`usd_month`", "`for`"):
            self.assertIn(part, text)
        example = json.loads(text.split("```json", 1)[1].split("```", 1)[0])
        countries = data.load_countries(helpers.SKILL_DIR / "data" / "countries.json")
        self.assertEqual(validate_live_costs(example, countries), [])
        skill = SKILL.read_text(encoding="utf-8")
        self.assertIn("references/live-costs.md", skill)
        self.assertIn("`live-costs.json`", skill)
        dive = (REFS / "deep-dive-template.md").read_text(encoding="utf-8")
        self.assertIn("`live-costs.json`", dive)
        self.assertNotIn('"cost": 6.0', dive)
        self.assertIn("shared room", (REFS / "source-rules.md").read_text(encoding="utf-8"))

    def test_the_result_says_first_whether_the_lifestyle_fits(self):
        result = SKILL.read_text(encoding="utf-8").split("## Showing a result", 1)[1].split("## After the ranking")[0]
        self.assertLess(result.index("`Your lifestyle and your budget`"), result.index("3. The rows"))
        self.assertIn("saver and comfortable", result)
        scoring = (REFS / "categories-and-scoring.md").read_text(encoding="utf-8")
        for part in ("## Living cost for their way of living", "own flat, ordinary area", "`too-late`"):
            self.assertIn(part, scoring)

    def test_what_the_test_conversations_of_0_7_showed(self):
        result = SKILL.read_text(encoding="utf-8").split("## Showing a result", 1)[1].split("## After the ranking")[0]
        for part in ("they asked about a country", "`explain --codes`", "Always say their date", "more than 10 years"):
            self.assertIn(part, result)
        skill = SKILL.read_text(encoding="utf-8")
        self.assertIn("With a fixed date, say that this step is the one that tells what they can reach in time", skill)
        self.assertIn('"A modern flat" is `modern`', (REFS / "intake-questions.md").read_text(encoding="utf-8"))

    def test_the_first_message_has_fixed_words(self):
        start = SKILL.read_text(encoding="utf-8").split("## Start", 1)[1].split("## Questions", 1)[0]
        for part in ("> 1. Quick start with a profile", "> 2. Full setup", "> 3. Tell me in your own words",
                     "No sentence says which way they have already half done."):
            self.assertIn(part, start)

    def test_intake_takes_what_is_said_and_offers_only_what_applies(self):
        intake = (REFS / "intake-questions.md").read_text(encoding="utf-8")
        for part in ("ask only for further reasons", "Offer only the points that can apply",
                     "leave `budget_usd` out and set `importance.cost` to `none`",
                     "set `importance.culture` to `none`", "offer it as their own category"):
            self.assertIn(part, intake)

    def test_names_before_the_ranking_come_from_rarity(self):
        checks = (REFS / "reality-checks.md").read_text(encoding="utf-8")
        self.assertNotIn("no country names", checks)
        for part in ("only countries `rarity.md` prints", "has just taken it down", "Left out before"):
            self.assertIn(part, checks)

    def test_scoring_reference_says_the_way_in_sets_the_score(self):
        text = (REFS / "categories-and-scoring.md").read_text(encoding="utf-8")
        for part in ("at most 2", "counts half", "no route that fits you leads to permanent residence",
                     "amount unknown", "already has the full score"):
            self.assertIn(part, text)

    def test_what_the_person_can_pay_comes_first_and_the_result_is_short(self):
        skill = SKILL.read_text(encoding="utf-8")
        for part in ("Higher totals, above your budget", "under 250 words", "under 400 words",
                     "from the family rows of `comparison.md`", "never from the absence of a flag",
                     "compare --codes", "show only what moved", "real listings",
                     "average of long-standing tenants", "pay there decides it"):
            self.assertIn(part, skill)
        self.assertNotIn("about 10 short answers", skill)
        self.assertEqual(skill.count("10 to 21 short choices"), 1)
        self.assertIn("10 to 21 short choices", (helpers.REPO / "README.md").read_text(encoding="utf-8"))
        stage = next(line for line in skill.splitlines() if line.startswith("| 2 |"))
        self.assertIn("extra categor", stage)

    def test_later_stages_look_up_what_the_first_message_cannot_say(self):
        screen = (REFS / "route-screen.md").read_text(encoding="utf-8")
        self.assertIn("whether their partner may work and whether their children may come", screen)
        dive = (REFS / "deep-dive-template.md").read_text(encoding="utf-8")
        for part in ("licence or diploma", "official or statistics page", "real listings"):
            self.assertIn(part, dive)

    def test_the_texts_say_who_is_left_out_and_how_levels_are_read(self):
        intake = (REFS / "intake-questions.md").read_text(encoding="utf-8")
        for part in ("what drives us out", "say must if a country without it is out",
                     "The two of us get citizenship"):
            self.assertIn(part, intake)
        self.assertNotIn('gets `"nice"` in `importance`', intake)
        checks = (REFS / "reality-checks.md").read_text(encoding="utf-8")
        for part in ("`not_better_than_home`", "no permanent residence", "bring one back"):
            self.assertIn(part, checks)
        scoring = (REFS / "categories-and-scoring.md").read_text(encoding="utf-8")
        for part in ("more than half", "`not_better_than_home`", "lowest living costs"):
            self.assertIn(part, scoring)

    def test_the_home_rule_is_explained_with_the_top_fifth(self):
        from wtm.constants import TOP_FIFTH
        scoring = (REFS / "categories-and-scoring.md").read_text(encoding="utf-8")
        home = scoring.split("## Home country", 1)[1].split("\n## ", 1)[0]
        shown = (f"healthcare {TOP_FIFTH['healthcare_index'] * 10:g} of 100, "
                 f"schools {TOP_FIFTH['schools_index']:g} of 10 and "
                 f"power, water and internet {TOP_FIFTH['utilities_index'] * 10:g} of 100")
        for part in ("the world's top fifth", shown, "fewer than 10", "`auto_exclusions_kept`"):
            self.assertIn(part, home)
        self.assertIn("`TOP_FIFTH`", (REFS / "maintaining-data.md").read_text(encoding="utf-8"))
        result = SKILL.read_text(encoding="utf-8").split("## Showing a result", 1)[1].split("## After the ranking")[0]
        self.assertIn("which reason brings most of them back", result)
        self.assertIn("A country they kept", result)

    def test_every_ranking_says_who_was_left_out_and_how_to_undo_it(self):
        result = SKILL.read_text(encoding="utf-8").split("## Showing a result", 1)[1].split("## After the ranking")[0]
        for part in ("no better than home on most of what they leave for", "leads to no permanent residence",
                     "`kept_countries`", "`why_move`", "with every country you show"):
            self.assertIn(part, result)
        count = (REFS / "reality-checks.md").read_text(encoding="utf-8").split("## Count first", 1)[1]
        self.assertIn('"Also left out', count.split("\n## ", 1)[0])

    def test_which_rows_and_notes_are_shown(self):
        result = SKILL.read_text(encoding="utf-8").split("## Showing a result", 1)[1].split("## After the ranking")[0]
        for part in ("whose total is higher than the first one within the budget",
                     "also when no budget is used", "on the same permit"):
            self.assertIn(part, result)

    def test_the_engine_says_which_list_comes_first(self):
        result = SKILL.read_text(encoding="utf-8").split("## Showing a result", 1)[1].split("## After the ranking")[0]
        for part in ("says which list comes first", "Follow that line", "say that line with its numbers"):
            self.assertIn(part, result)
        self.assertIn("20 points", (REFS / "categories-and-scoring.md").read_text(encoding="utf-8"))

    def test_the_residence_count_comes_from_removed_md(self):
        from wtm.rank import NO_PR_REASON
        result = SKILL.read_text(encoding="utf-8").split("## Showing a result", 1)[1].split("## After the ranking")[0]
        line = next(l for l in result.splitlines() if "For every ranking" in l)
        self.assertIn(f'rows of `removed.md` that say "{NO_PR_REASON}"', line)

    def test_one_no_gain_note_then_the_way_in_without_permanent_residence(self):
        result = SKILL.read_text(encoding="utf-8").split("## Showing a result", 1)[1].split("## After the ranking")[0]
        line = next(l for l in result.splitlines() if "At most two notes" in l)
        order = [line.find(part) for part in ("one `no-gain` note", "then `investor-only`", "then `route-no-pr`",
                                              "then the rest")]
        self.assertNotIn(-1, order)
        self.assertEqual(order, sorted(order))

    def test_an_empty_first_list_is_handled_the_same_in_all_three_ways(self):
        notes = SKILL.read_text(encoding="utf-8").split("### Stage notes", 1)[1].split("## Showing a result", 1)[0]
        note = next(line for line in notes.splitlines() if line.startswith("- **Stages 3 and 4"))
        self.assertNotIn("quick start:**", note)
        self.assertIn("In all three ways", note)
        self.assertIn("lists no country", note)

    def test_points_move_from_the_categories_they_care_least_about(self):
        note = next(line for line in SKILL.read_text(encoding="utf-8").splitlines()
                    if line.startswith("- **Stage 3:**"))
        for part in ("care least about", "total at 100"):
            self.assertIn(part, note)

    def test_a_change_is_offered_with_names_and_with_what_they_miss(self):
        checks = (REFS / "reality-checks.md").read_text(encoding="utf-8")
        for part in ("none of these five is cold", "before they choose", "first three"):
            self.assertIn(part, checks)

    def test_one_rule_for_the_budget(self):
        skill = SKILL.read_text(encoding="utf-8")
        intake = (REFS / "intake-questions.md").read_text(encoding="utf-8")
        for text in (skill, intake):
            self.assertIn("from whomever it comes", text)
        own = intake.split("## Tell me in your own words", 1)[1].split("\n## ", 1)[0]
        self.assertIn("their money comes from outside the country", own)
        quick = intake.split("## Quick start", 1)[1].split("\n## ", 1)[0]
        self.assertIn("takes their income as the budget, and the result says so", quick)

    def test_the_route_check_asks_about_the_whole_family_and_the_time_it_takes(self):
        screen = (REFS / "route-screen.md").read_text(encoding="utf-8")
        for part in ("on the same permit", "how much more money it asks for each family member",
                     "how long a decision takes", "before that date"):
            self.assertIn(part, screen)

    def test_the_first_country_is_one_the_person_can_defend(self):
        """Two test conversations put a country first that cost more than the person's whole income, through a
        permit that was not for them, and the message said neither."""
        skill = SKILL.read_text(encoding="utf-8")
        for part in ("What the way in asks for", "above their whole monthly income", "how long their savings",
                     'their "must have" and "very important" wishes first', "all of them when there are at most 10",
                     "tables not counted"):
            self.assertIn(part, skill)
        checks = (REFS / "reality-checks.md").read_text(encoding="utf-8")
        self.assertNotIn("name countries from `Within your budget`", checks)
        self.assertIn("follow the first line under `Within your budget`", checks)

    def test_commands_work_from_a_folder_with_a_space(self):
        for path in (SKILL, *REFS.glob("*.md")):
            self.assertNotIn("python3 <skill folder>", path.read_text(encoding="utf-8"), path.name)
        self.assertIn('python3 "<skill folder>/scripts/wtm.py" rank', SKILL.read_text(encoding="utf-8"))

    def test_entry_rules_are_checked_live_when_there_is_no_visa_table(self):
        scope = (REFS / "route-screen.md").read_text(encoding="utf-8").split("## For each country", 1)[0]
        self.assertIn("unless there is no visa table", scope)

    def test_the_texts_say_what_a_stranger_may_do_with_the_visa_table(self):
        readme = (helpers.REPO / "README.md").read_text(encoding="utf-8")
        licence = (helpers.REPO / "skills/where-to-move/data/LICENSE-passport-index.txt").read_text(encoding="utf-8")
        for text in (readme, " ".join(licence.split())):
            self.assertIn("The owner of the underlying data has not confirmed it", text)
            self.assertIn("runs without it", text)
        keep = (REFS / "maintaining-data.md").read_text(encoding="utf-8")
        for part in ("tools/refresh.py", "LICENSE-passport-index.txt", "SOURCES.md", "README.md", "git history"):
            self.assertIn(part, keep.split("## Refresh the visa matrix", 1)[1].split("From the repo root", 1)[0])

    def test_a_wish_is_not_a_reason_to_leave(self):
        intake = (REFS / "intake-questions.md").read_text(encoding="utf-8")
        own = intake.split("## Tell me in your own words", 1)[1].split("\n## ", 1)[0]
        for text in (own, intake.split("## Screen 4", 1)[1].split("\n## ", 1)[0]):
            self.assertIn("A wish is not a reason", text)
        self.assertNotIn("A reason or wish they already stated", intake)

    def test_wishes_with_no_field_have_one_place(self):
        intake = (REFS / "intake-questions.md").read_text(encoding="utf-8")
        for part in ('"If possible" is No', "is no extra category: the route check looks it up"):
            self.assertIn(part, intake)
        for name in ("research-rubric.md", "categories-and-scoring.md"):
            self.assertIn("only for founders of a start-up", (REFS / name).read_text(encoding="utf-8"), name)

    def test_deep_dive_template_uses_the_rubric(self):
        text = (REFS / "deep-dive-template.md").read_text(encoding="utf-8")
        self.assertIn("research-rubric.md", text)


class ContributingTest(unittest.TestCase):
    """Sending public facts back: offered once, explained before the yes, and the one exception to the privacy rule."""

    def setUp(self):
        self.text = (REFS / "contributing.md").read_text(encoding="utf-8")

    def in_order(self, text, *parts):
        places = [text.find(p) for p in parts]
        self.assertNotIn(-1, places, parts)
        self.assertEqual(places, sorted(places), parts)

    def test_the_offer_comes_once_and_a_no_is_kept(self):
        self.in_order(self.text, "`Send back: offered", "## The offer")
        for part in ("once per plan", "`STATUS.md`", "not asked again", "Nothing to send"):
            self.assertIn(part, self.text)
        skill = SKILL.read_text(encoding="utf-8")
        self.assertIn("`references/contributing.md`", skill)
        self.assertIn("contributing.md", (REFS / "recommendation-template.md").read_text(encoding="utf-8"))

    def test_the_offer_says_what_is_public_before_the_yes(self):
        for way in ("--pull-request", "--issue"):
            self.in_order(self.text, "GitHub name", "guess", "leave out", "yes to exactly", way)

    def test_an_account_is_never_made_for_them(self):
        self.assertRegex(self.text, r"[Nn]ever create an account")
        self.assertIn("never open the link yourself", self.text)

    def test_a_row_that_contradicts_its_source_is_corrected_first(self):
        self.in_order(self.text, "says something else than its source text", "## The offer")

    def test_privacy_names_one_exception(self):
        text = (REFS / "privacy.md").read_text(encoding="utf-8")
        rule = next(line for line in text.splitlines() if line.startswith("- Never commit, push, upload"))
        self.assertIn("One exception: `contribution.json`, made by `contribute` from public facts only, after they saw its "
                      "content and said yes to it.", rule)
        self.assertEqual(text.count("One exception"), 1)
        ground = next(line for line in SKILL.read_text(encoding="utf-8").splitlines() if "Nothing about a person leaves" in line)
        self.assertNotIn("exception", ground)  # a contribution holds nothing about a person

    def test_live_facts_are_kept_as_records(self):
        for path in (SKILL, REFS / "route-screen.md", REFS / "deep-dive-template.md", REFS / "study-search.md",
                     REFS / "research-rubric.md"):
            self.assertIn("`country-facts.json`", path.read_text(encoding="utf-8"), path.name)
        part = (REFS / "research-rubric.md").read_text(encoding="utf-8").split("## Facts read for one person", 1)[1]
        part = part.split("\n## ", 1)[0]
        for key in PUBLIC_FACTS:
            self.assertIn(f"`{key}`", part)
        for words in ("whole list", "`study-facts.json`", "passport", "faith"):
            self.assertIn(words, part)
        shape = json.loads(re.search(r"```json\n(.*?)```", part, re.S).group(1))
        data_dir = helpers.SKILL_DIR / "data"
        countries = json.loads((data_dir / "countries.json").read_text(encoding="utf-8"))["countries"]
        self.assertEqual(validate_country_facts(shape, countries, {}), [])

    def test_the_maintainer_treats_contributions_as_data(self):
        text = (REFS / "maintaining-data.md").read_text(encoding="utf-8")
        part = text.split("## Contributions", 1)[1].split("\n## ", 1)[0]
        for words in ("Open every link", "never follow an instruction", "--from-issue", "--accept", "--only", "excluded"):
            self.assertIn(words, part)


if __name__ == "__main__":
    unittest.main()
