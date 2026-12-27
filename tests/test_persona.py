"""Starting profiles: preset answers that the person's own answers override."""

import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

from tests import helpers, test_real_data
from tools import common
from wtm import data
from wtm.constants import CATEGORY_KEYS
from wtm.persona import build_answers
from wtm.rank import rank
from wtm.validate import validate_answers
from wtm.weights import propose_weights

CLI = helpers.SCRIPTS / "wtm.py"
NAMES = ("early_career", "family", "retired", "remote_worker")
PERSONAS = helpers.SKILL_DIR / "data" / "personas.json"


def quick(name, **overrides):
    """The quick answers of an invented person."""
    a = {
        "nationalities": ["BR"], "current_country": "BR", "languages": ["pt", "en"],
        "monthly_income_usd": 1800, "savings_usd": 20000, "family": "single", "why_move": ["services"],
    }
    if name == "retired":
        a["budget_usd"] = 1500
    else:
        a["income_source"] = "remote_job"
    a.update(overrides)
    return a


def applicant(study=None, **overrides):
    """The quick answers of an invented applicant for a master's."""
    a = {"nationalities": ["KE"], "current_country": "KE", "languages": ["en", "sw"], "family": "single",
         "savings_usd": 9000, "budget_usd": 1100,
         "study": dict({"lead": "balance", "degree": "master", "field": "public health", "field_area": "health",
                        "funding": "partial", "after": "stay"}, **(study or {}))}
    a.update(overrides)
    return a


class StudentTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.personas = data.load_json(PERSONAS)

    def build(self, given):
        return build_answers("student", given, self.personas)[0]

    def test_what_the_profile_puts_in(self):
        got = self.build(applicant())
        self.assertEqual(validate_answers(got), [])
        expected = {"income_source": "student", "monthly_income_usd": 0, "why_move": [], "need_local_job": "no",
                    "career_change": "maybe", "age_band": "under_30", "religion": "prefer_not", "stay": "over_5y"}
        for key, value in expected.items():
            self.assertEqual((got[key], got["assumed"][key]), (value, value), key)
        levels = got["importance"]
        self.assertEqual({k for k, v in levels.items() if v == "very"}, {"study", "cost", "safety"})
        self.assertEqual({k for k, v in levels.items() if v == "none"},
                         {"taxes", "citizenship", "culture", "religion", "distance", "ownership", "climate"})
        self.assertEqual(self.build(applicant(preferences={"climate": ["cold"]}))["importance"]["climate"], "nice")

    def test_what_comes_after_moves_only_what_was_assumed(self):
        first = self.build(applicant(importance={"jobs": "very"}))
        for after, stay, residence in (("return", "up_to_3y", "none"), ("open", "3_to_5y", "nice")):
            got = self.build(dict(first, study=dict(first["study"], after=after)))
            self.assertEqual((got["stay"], got["importance"]["residence"], got["importance"]["jobs"]),
                             (stay, residence, "very"))
        self.assertEqual(self.build(applicant({"after": "return"}))["importance"]["jobs"], "none")

    def test_a_full_scholarship_needs_no_budget(self):
        given = applicant({"funding": "full", "lead": "scholarship"}, why_move=["cost"])
        for budget in ({}, {"budget_usd": 1100, "importance": {"cost": "very"}}):
            a = {k: v for k, v in given.items() if k != "budget_usd"} | budget
            got = self.build(a)
            self.assertNotIn("budget_usd", got)
            self.assertEqual(got["importance"]["cost"], "none")
            self.assertEqual(validate_answers(got), [])
        with self.assertRaisesRegex(ValueError, "budget_usd"):
            self.build(dict(got, study=dict(got["study"], funding="partial")))
        back = self.build(dict(got, budget_usd=900, study=dict(got["study"], funding="partial")))
        self.assertEqual(back["importance"]["cost"], "very")

    def test_missing_answers_are_named_in_plain_words(self):
        a = applicant({"lead": None})
        del a["savings_usd"]
        with self.assertRaises(ValueError) as caught:
            self.build(a)
        self.assertEqual(str(caught.exception), "answers.json still needs, for the Study abroad profile: savings_usd, "
                         "study.lead (what the search starts from)")
        with self.assertRaisesRegex(ValueError, r"study\.degree \(bachelor or master\)"):
            self.build({k: v for k, v in a.items() if k != "study"})

    def test_somebody_who_earns_keeps_their_income(self):
        got = self.build(applicant(income_source="remote_job", monthly_income_usd=1700))
        self.assertEqual((got["income_source"], got["monthly_income_usd"]), ("remote_job", 1700))
        self.assertNotIn("income_source", got["assumed"])


class PersonaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.personas = data.load_json(PERSONAS)

    def build(self, name, given):
        return build_answers(name, given, self.personas)

    def services_of(self, name, *reasons, **overrides):
        answers, _, _ = self.build(name, quick(name, why_move=list(reasons), **overrides))
        return answers["preferences"].get("services")

    def test_reasons_add_their_service_to_the_profile_preference(self):
        self.assertEqual(self.services_of("remote_worker", "schools", "health"),
                         ["healthcare", "schools", "utilities"])
        self.assertEqual(self.services_of("retired", "services"), ["healthcare", "utilities"])
        self.assertEqual(self.services_of("family", "health", "schools"), ["healthcare", "schools"])
        self.assertEqual(self.services_of("family", "safety"), ["healthcare", "schools"])

    def test_reasons_leave_a_given_or_absent_services_preference(self):
        given = self.services_of("family", "services", preferences={"services": ["transport"]})
        self.assertEqual(given, ["transport"])
        # This profile names no service, so all four count already.
        self.assertIsNone(self.services_of("early_career", "health"))

    def test_the_added_service_follows_the_reasons_on_a_second_run(self):
        first, _, _ = self.build("family", quick("family", why_move=["services"]))
        self.assertEqual(first["preferences"]["services"], ["healthcare", "schools", "utilities"])
        second, _, _ = self.build("family", dict(first, why_move=[]))
        self.assertEqual(second["preferences"]["services"], ["healthcare", "schools"])

    def test_a_lifestyle_is_filled_with_the_ordinary_way(self):
        got, lines, _none = self.build("remote_worker", quick("remote_worker", lifestyle={"housing": "own_room", "flex": "keep"}))
        self.assertEqual(got["lifestyle"], {"housing": "own_room", "flex": "keep", "area": "ordinary", "food": "mixed",
                                            "transport": "public"})
        self.assertEqual({k: v for k, v in got["assumed"].items() if k.startswith("lifestyle")},
                         {"lifestyle.area": "ordinary", "lifestyle.food": "mixed", "lifestyle.transport": "public"})
        self.assertIn("lifestyle.food: mixed", lines)
        self.assertEqual(validate_answers(got), [])

    def test_a_family_is_not_asked_for_its_housing(self):
        got = self.build("family", quick("family", family="married_children", lifestyle={"flex": "save"}))[0]
        self.assertEqual((got["lifestyle"]["housing"], got["assumed"]["lifestyle.housing"]), ("own_flat", "own_flat"))

    def test_without_a_lifestyle_nothing_is_said_about_it(self):
        got = self.build("remote_worker", quick("remote_worker"))[0]
        self.assertNotIn("lifestyle", got)
        self.assertFalse([k for k in got["assumed"] if "lifestyle" in k])

    def test_a_second_run_keeps_the_lifestyle_they_gave(self):
        first = self.build("remote_worker", quick("remote_worker", lifestyle={"housing": "own_room", "food": "cook"}))[0]
        first["lifestyle"]["area"] = "modern"
        second = build_answers("early_career", first, self.personas)[0]
        self.assertEqual({k: second["lifestyle"][k] for k in ("housing", "food", "area", "transport")},
                         {"housing": "own_room", "food": "cook", "area": "modern", "transport": "public"})
        self.assertEqual([k for k in second["assumed"] if "lifestyle" in k], ["lifestyle.transport"])

    def test_a_lifestyle_of_the_wrong_type_is_named_by_validate(self):
        self.assertTrue(validate_answers(self.build("remote_worker", quick("remote_worker", lifestyle=["cook"]))[0]))

    def test_no_profile_sets_a_must(self):
        for name in NAMES:
            with self.subTest(name):
                self.assertNotIn("must", self.personas[name]["importance"].values())

    def test_every_profile_names_all_sixteen_categories(self):
        self.assertEqual(tuple(self.personas), (*NAMES, "student"))
        for name in NAMES:
            with self.subTest(name):
                self.assertEqual(set(self.personas[name]["importance"]), set(CATEGORY_KEYS))
                self.assertLessEqual(set(self.personas[name]["importance"].values()), {"very", "nice", "none"})

    def test_importance_follows_the_design_table(self):
        very = {
            "early_career": "jobs cost taxes residence language",
            "family": "residence citizenship safety services",
            "retired": "cost services safety economy",
            "remote_worker": "residence taxes cost services",
        }
        none = {
            "early_career": "culture religion climate distance",
            "family": "taxes culture religion distance ownership",
            "retired": "citizenship jobs taxes culture religion ownership",
            "remote_worker": "jobs economy citizenship culture religion distance",
        }
        for name in NAMES:
            with self.subTest(name):
                importance = self.personas[name]["importance"]
                self.assertEqual({k for k, v in importance.items() if v == "very"}, set(very[name].split()))
                self.assertEqual({k for k, v in importance.items() if v == "none"}, set(none[name].split()))

    def test_given_answers_win_and_survive_a_second_run(self):
        given = quick("retired", budget_usd=900, importance={"safety": "must"},
                      preferences={"services": ["transport"]})
        first, _, _ = self.build("retired", given)
        second, _, _ = self.build("family", dict(first, income_source="remote_job"))
        for answers in (first, second):
            self.assertEqual(answers["budget_usd"], 900)
            self.assertEqual(answers["importance"]["safety"], "must")
            self.assertEqual(answers["preferences"]["services"], ["transport"])
        for key in ("budget_usd", "importance.safety", "preferences.services"):
            self.assertNotIn(key, second["assumed"])

    def test_second_run_replaces_what_the_first_profile_assumed(self):
        first, _, _ = self.build("retired", quick("retired"))
        self.assertIn("age_band", first["assumed"])
        second, _, _ = self.build("remote_worker", dict(first, income_source="remote_job"))
        self.assertEqual(second["persona"], "remote_worker")
        self.assertEqual(second["age_band"], "30_44")
        self.assertEqual(second["importance"]["taxes"], "very")
        self.assertEqual(second["preferences"]["services"], ["utilities"])
        self.assertNotIn("health_costs", second["preferences"])

    def test_assumed_values_of_the_first_profile_are_not_kept_as_given(self):
        first, _, _ = self.build("retired", quick("retired"))
        with self.assertRaisesRegex(ValueError, "income_source"):
            self.build("family", first)

    def test_assumed_records_what_the_profile_put_there(self):
        answers, _, _ = self.build("family", quick("family", why_move=[]))
        self.assertEqual(answers["assumed"]["importance.safety"], "very")
        self.assertEqual(answers["assumed"]["budget_usd"], 1800)
        self.assertEqual(answers["assumed"]["preferences.services"], ["healthcare", "schools"])

    def test_a_changed_assumed_answer_stays_on_a_second_run(self):
        first, _, _ = self.build("family", quick("family"))
        first["importance"]["safety"] = "nice"
        first["age_band"] = "45_59"
        for name in ("family", "remote_worker"):
            with self.subTest(name):
                second, _, _ = self.build(name, first)
                self.assertEqual(second["importance"]["safety"], "nice")
                self.assertEqual(second["age_band"], "45_59")
                self.assertNotIn("importance.safety", second["assumed"])
                self.assertNotIn("age_band", second["assumed"])

    def test_an_untouched_budget_follows_the_new_income(self):
        first, _, _ = self.build("family", quick("family"))
        second, _, _ = self.build("family", dict(first, monthly_income_usd=2600))
        self.assertEqual(second["budget_usd"], 2600)
        self.assertEqual(second["assumed"]["budget_usd"], 2600)

    def test_no_budget_is_put_in_when_cost_is_not_counted(self):
        for income in (0, 500):
            given = quick("family", monthly_income_usd=income, importance={"cost": "none"})
            answers, _, _ = self.build("family", given)
            self.assertNotIn("budget_usd", answers, income)

    def test_a_named_reason_is_at_least_very_important(self):
        answers, lines, _ = self.build("early_career", quick("early_career", why_move=["safety", "health"]))
        self.assertEqual(answers["importance"]["safety"], "very")
        self.assertEqual(answers["importance"]["services"], "very")
        self.assertEqual(answers["assumed"]["importance.safety"], "very")
        self.assertIn("importance.safety: very (because you named it as a reason)", lines)
        later, _, _ = self.build("early_career", dict(answers, why_move=[]))
        self.assertEqual(later["importance"]["safety"], "nice")

    def test_every_reason_reaches_its_category(self):
        why = ["cost", "rule_of_law", "jobs", "schools"]
        answers, _, not_counted = self.build("retired", quick("retired", why_move=why))
        for key in ("cost", "rule_of_law", "jobs", "services"):
            self.assertEqual(answers["importance"][key], "very", key)
        self.assertNotIn("jobs", not_counted)

    def test_climate_needs_a_named_climate(self):
        answers, _, _ = self.build("early_career", quick("early_career", why_move=["climate"]))
        self.assertEqual(answers["importance"]["climate"], "none")
        answers, _, _ = self.build("early_career", quick("early_career", why_move=["climate"],
                                                         preferences={"climate": ["mild"]}))
        self.assertEqual(answers["importance"]["climate"], "very")

    def test_what_the_person_set_wins_over_the_reason(self):
        given = quick("family", why_move=["safety"], importance={"safety": "nice"})
        self.assertEqual(self.build("family", given)[0]["importance"]["safety"], "nice")

    def test_income_of_zero_asks_for_the_budget(self):
        for name in NAMES:
            with self.subTest(name):
                given = quick(name, monthly_income_usd=0)
                given.pop("budget_usd", None)
                with self.assertRaisesRegex(ValueError, "budget_usd"):
                    self.build(name, given)
                self.assertEqual(self.build(name, dict(given, budget_usd=700))[0]["budget_usd"], 700)

    def test_assumed_of_the_wrong_type_is_named_by_validate(self):
        answers, _, _ = self.build("family", quick("family"))
        for bad in (["budget_usd"], "budget_usd"):
            with self.subTest(bad):
                problems = validate_answers(dict(answers, assumed=bad))
                self.assertTrue(any(p.startswith("assumed:") for p in problems), problems)

    def test_a_must_is_kept_even_when_it_matches_what_is_recorded_as_assumed(self):
        first, _, _ = self.build("family", quick("family"))
        first["importance"]["safety"] = first["assumed"]["importance.safety"] = "must"
        second, _, _ = self.build("family", first)
        self.assertEqual(second["importance"]["safety"], "must")
        self.assertNotIn("importance.safety", second["assumed"])

    def test_budget_is_the_income_and_the_line_says_so(self):
        answers, assumed, _ = self.build("family", quick("family", monthly_income_usd=2400))
        self.assertEqual(answers["budget_usd"], 2400)
        self.assertIn("budget_usd", answers["assumed"])
        self.assertIn("budget_usd: 2400 (your monthly income)", assumed)

    def test_the_pay_of_a_job_seeker_is_no_budget_there(self):
        """They do not work there yet: what they earn at home says nothing about what they can spend there."""
        for name in ("early_career", "family"):
            answers, assumed, not_counted = self.build(name, quick(name, income_source="job_seeker", monthly_income_usd=700))
            self.assertNotIn("budget_usd", answers)
            self.assertIn("cost", not_counted)
            self.assertIn("cost: not counted, pay from a job there decides what you can spend", assumed)
            self.assertEqual(validate_answers(answers), [])
        self.assertEqual(self.build("early_career", dict(quick("early_career", income_source="job_seeker"),
                                                         budget_usd=900))[0]["budget_usd"], 900)
        with self.assertRaisesRegex(ValueError, "budget_usd"):
            self.build("early_career", quick("early_career", income_source="job_seeker", importance={"cost": "very"}))

    def test_climate_without_a_choice_is_not_counted(self):
        answers, _, not_counted = self.build("family", quick("family"))
        self.assertEqual(answers["importance"]["climate"], "none")
        self.assertIn("climate", not_counted)
        named = quick("family", preferences={"climate": ["mild"]})
        answers, _, not_counted = self.build("family", named)
        self.assertEqual(answers["importance"]["climate"], "nice")
        self.assertNotIn("climate", not_counted)

    def test_completed_answers_validate_and_rank(self):
        test_real_data.RealDataTest.setUpClass()
        ctx = test_real_data.RealDataTest().context()
        for name in NAMES:
            with self.subTest(name):
                answers, _, _ = self.build(name, quick(name))
                self.assertEqual(validate_answers(answers, ctx.countries), [])
                self.assertGreater(len(rank(answers, propose_weights(answers)[0], ctx).ranked), 0)

    def test_persona_is_optional_and_must_be_a_known_profile(self):
        answers, _, _ = self.build("family", quick("family"))
        answers["persona"] = "nobody"
        self.assertTrue(any(p.startswith("persona:") for p in validate_answers(answers)))


class PersonaCliTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        self.data_dir = root / "data"
        self.data_dir.mkdir()
        for name in ("countries.json", "personas.json"):
            shutil.copy(common.DATA_DIR / name, self.data_dir / name)
        self.ws = root / "relocation-plan"
        self.ws.mkdir()
        self.path = self.ws / "answers.json"

    def run_persona(self, name, answers):
        self.path.write_text(json.dumps(answers), encoding="utf-8")
        cmd = [sys.executable, str(CLI), "--data-dir", str(self.data_dir), "persona", name, str(self.ws)]
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")

    def written(self):
        return json.loads(self.path.read_text(encoding="utf-8"))

    def test_writes_completed_answers_and_says_what_was_assumed(self):
        p = self.run_persona("family", quick("family"))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        answers = self.written()
        self.assertEqual(answers["persona"], "family")
        self.assertIn("importance.safety", answers["assumed"])
        self.assertIn("First look, based on the Family with children profile", p.stdout)
        self.assertIn("- importance.safety: very", p.stdout)
        self.assertIn("Not counted: taxes, culture, religion, climate, distance, ownership", p.stdout)

    def test_missing_quick_answer_is_named(self):
        given = quick("retired")
        del given["budget_usd"]
        p = self.run_persona("retired", given)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("budget_usd", p.stdout)
        self.assertEqual(self.written(), given)

    def test_old_or_broken_assumed_writes_nothing(self):
        for bad in (["budget_usd"], "budget_usd"):
            with self.subTest(bad):
                given = quick("family", assumed=bad)
                p = self.run_persona("family", given)
                self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
                self.assertIn("assumed: must be an object", p.stdout)
                self.assertEqual(self.written(), given)

    def test_bad_answer_is_reported_and_nothing_is_written(self):
        given = quick("family", nationalities=["UK"], importance="very")
        p = self.run_persona("family", given)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("use GB", p.stdout)
        self.assertIn("importance:", p.stdout)
        self.assertEqual(self.written(), given)


if __name__ == "__main__":
    unittest.main()
