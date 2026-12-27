"""Starting profiles: complete a person's quick answers from a preset in personas.json."""

import copy
import json

from .constants import STUDY_NEEDED, category_keys
from .lifestyle import REFERENCE
from .scoring import SERVICE_FACTS

# Somebody who studies or brings an income does not live on a work permit.
EARLY_JOB = {"student": "maybe", "remote_job": "no", "freelance_business": "no"}
# What the profile puts in that rests on what they plan after the degree.
AFTER_STAY = {"stay": "over_5y", "open": "3_to_5y", "return": "up_to_3y"}
STUDY_WORDS = {"lead": "what the search starts from", "degree": "bachelor or master", "field": "what they want to study",
               "funding": "who pays", "after": "stay there, go back or open"}
# Asked of everyone, unless the profile has a list of its own in "quick". A profile can name one more in "asks".
QUICK = ("nationalities", "current_country", "languages", "monthly_income_usd", "savings_usd", "family", "why_move")
# The service a reason for moving asks about.
REASON_SERVICES = {"health": "healthcare", "schools": "schools", "services": "utilities"}
# The category each reason for moving is about.
REASON_CATEGORIES = {"safety": "safety", "cost": "cost", "climate": "climate", "rule_of_law": "rule_of_law",
                     "jobs": "jobs", "health": "services", "schools": "services", "services": "services"}
# Groups whose keys are given or assumed one by one.
NESTED = ("importance", "preferences", "lifestyle")


def _given_only(answers):
    """The answers the person gave: all but those that still equal what `assumed` records. A "must" is
    always theirs, because no profile sets one.
    Known limit: a value the person confirms as it is looks assumed, and another profile may change it."""
    assumed = answers.get("assumed", {})
    if not isinstance(assumed, dict):
        raise ValueError("assumed: must be an object such as {\"budget_usd\": 1200}. Remove it to keep every answer")

    def theirs(path, value):
        return path not in assumed or value != assumed[path] or value == "must"
    given = {}
    for key, value in answers.items():
        if key in ("persona", "assumed"):
            continue
        if key in NESTED and isinstance(value, dict):
            given[key] = {k: v for k, v in value.items() if theirs(f"{key}.{k}", v)}
        elif theirs(key, value):
            given[key] = value
    return given


def _study(answers):
    study = answers.get("study")
    return study if isinstance(study, dict) else {}


def _by_study(key, value, study):
    """The value of a student profile that rests on their study answers."""
    if key == "stay":
        return AFTER_STAY.get(study.get("after"), value)
    if key in ("importance.residence", "importance.jobs") and study.get("after") == "return":
        return "none"
    return "none" if key == "importance.cost" and study.get("funding") == "full" else value


def _text(value):
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def build_answers(name, given, personas):
    """(completed answers, one line per assumed value, categories not counted). `given` wins on every key.
    ValueError names the quick answers that are missing."""
    profile = personas[name]
    answers = _given_only(given)
    study = _study(answers)
    if study.get("funding") == "full":
        # The scholarship pays, so nothing they said about money counts, see study.settle.
        answers.pop("budget_usd", None)
        if isinstance(answers.get("importance"), dict):
            answers["importance"].pop("cost", None)
    # A person who does not count the cost may not know a budget yet, so none is asked or put in.
    importance = answers.get("importance")
    no_budget = (isinstance(importance, dict) and importance.get("cost") == "none") or study.get("funding") == "full"
    # Somebody who still looks for work there does not earn there yet, and today's pay says nothing about that one.
    no_pay_yet = (not no_budget and answers.get("income_source") == "job_seeker" and answers.get("budget_usd") is None)
    own_cost = isinstance(importance, dict) and importance.get("cost") is not None
    if no_pay_yet and not own_cost:
        no_budget = True
    quick = tuple(profile.get("quick", QUICK)) + ((profile["asks"],) if "asks" in profile else ())
    asked = [k for k in quick if not (no_budget and k == "budget_usd")]
    missing = [k for k in asked if answers.get(k) is None]
    if name == "student":
        missing += [f"study.{k} ({STUDY_WORDS[k]})" for k in STUDY_NEEDED if study.get(k) is None]
    # The budget defaults to the income, and an income of 0 says nothing about it.
    unsaid = not no_budget and "budget_usd" not in missing and "budget_usd" not in answers
    if unsaid and (no_pay_yet or answers.get("monthly_income_usd") == 0):
        missing.append("budget_usd")
    if missing:
        raise ValueError(f"answers.json still needs, for the {profile['label']} profile: {', '.join(missing)}")

    assumed, lines = {}, []

    def assume(target, key, value, path, note=""):
        if key in target:
            return
        target[key] = copy.deepcopy(value)
        assumed[path] = copy.deepcopy(value)
        if not (path.startswith("importance.") and value == "none"):
            lines.append(f"{path}: {_text(value)}{note}")

    for key, value in profile["defaults"].items():
        if key == "need_local_job" and name == "early_career":
            value = EARLY_JOB.get(answers["income_source"], value)
        assume(answers, key, _by_study(key, value, study) if name == "student" else value, key)
    if str(answers["family"]).endswith("_children") and answers.get("adults") is None:
        assume(answers, "children", 2, "children", " (under 14, how many was not said)")
    if not no_budget:
        assume(answers, "budget_usd", answers["monthly_income_usd"], "budget_usd", " (your monthly income)")

    # The quick start asks for the housing and the flexibility alone, and a family for the flexibility.
    if isinstance(answers.get("lifestyle"), dict):
        for part, value in REFERENCE.items():
            assume(answers["lifestyle"], part, value, f"lifestyle.{part}")

    for group in ("preferences", "importance"):
        own = answers.setdefault(group, {})
        if not isinstance(own, dict):
            continue  # validate_answers reports it
        for key, value in profile[group].items():
            note = ""
            if key == "services" and group == "preferences":
                value = _with_reasons(value, answers.get("why_move"))
            if group == "importance" and key in _reason_categories(answers.get("why_move")):
                value, note = "very", " (because you named it as a reason)"
            if group == "importance" and key == "climate" and not _named_climate(answers):
                value, note = "none", ""
            if group == "importance" and key == "cost" and no_pay_yet:
                value, note = "none", ""
            if name == "student" and _by_study(f"{group}.{key}", value, study) != value:
                value, note = "none", ""
            assume(own, key, value, f"{group}.{key}", note)

    if no_pay_yet and not own_cost:
        lines.append("cost: not counted, pay from a job there decides what you can spend")
    importance = answers["importance"] if isinstance(answers["importance"], dict) else {}
    not_counted = [k for k in category_keys(answers) if importance.get(k) == "none"]
    answers.update(persona=name, assumed=assumed)
    return answers, lines, not_counted


def _reason_categories(reasons):
    return {REASON_CATEGORIES[r] for r in reasons if r in REASON_CATEGORIES} if isinstance(reasons, list) else set()


def _with_reasons(services, reasons):
    """The profile's services plus those the person moves for."""
    asked = [REASON_SERVICES[r] for r in REASON_SERVICES if isinstance(reasons, list) and r in reasons]
    return [s for s in SERVICE_FACTS if s in services or s in asked]


def _named_climate(answers):
    """True when the person said which climate or nature they want, so the category has something to score."""
    prefs = answers["preferences"]
    return isinstance(prefs, dict) and bool(prefs.get("climate") or prefs.get("nature"))
