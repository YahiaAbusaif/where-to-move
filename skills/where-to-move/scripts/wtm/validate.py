"""Check answers.json and weights.json before the engine uses them."""

import math
import re

from .constants import (
    CULTURE_REGIONS,
    IMPORTANCE_SHARES,
    PERSONAS,
    STUDY_CHOICES,
    STUDY_KEYS,
    STUDY_NEEDED,
    STUDY_TEXTS,
    category_keys,
)
from .lifestyle import AREA, FOOD, HOUSING, REFERENCE, TRANSPORT
from .scoring import household_size
from .timing import last_day

CODE = re.compile(r"^[A-Z]{2}$")
MONTH = re.compile(r"\d{4}-(0[1-9]|1[0-2])")
CODE_HINTS = {"UK": "GB"}
CODE_LISTS = ("nationalities", "spouse_nationalities", "blacklist", "auto_exclusions_kept", "kept_countries",
              "route_failed", "too_late")
ENUMS = {
    "income_source": ("remote_job", "freelance_business", "job_seeker", "retired_passive", "student"),
    "need_local_job": ("yes", "maybe", "no"),
    "career_change": ("yes", "maybe", "no"),
    "age_band": ("under_30", "30_44", "45_59", "60_plus"),
    "family": ("single", "married", "married_children", "single_children", "other"),
    "stay": ("short_visits", "up_to_3y", "3_to_5y", "over_5y"),
}
NUMBERS = ("monthly_income_usd", "savings_usd", "budget_usd")
BAND_MAXES = ("income_band_max", "savings_band_max")
VISIT_DAYS = (14, 30, 60, 90)
# Left out for "only if nothing else fits" and for people who are not asked.
INVEST = ("yes", "no")
PREF_ENUMS = {
    "entry_max": ("visa_free", "on_arrival", "easy_visa"),
    "taxes": ("low", "balanced", "high_ok"),
    "religion_env": ("muslim_majority", "christian_majority", "practise_freely"),
    "safety_limit": ("safer", "same", "less_ok", "fixed"),
}
PREF_LISTS = {
    "cultures": CULTURE_REGIONS,
    "services": ("healthcare", "schools", "utilities", "transport"),
    "climate": ("cold", "mild", "warm_hot"),
    "nature": ("coast", "mountains", "forests"),
    "ownership": ("property", "business"),
    "justice": ("corruption", "same_law", "speech"),
    "family_citizenship": ("birth", "children", "wife", "husband"),
}
WHY_MOVE = ("climate", "cost", "services", "rule_of_law", "safety", "jobs", "health", "schools")
LANGUAGE_MODES = ("speak", "close", "learn_any", "target")


LIFESTYLE = {"housing": tuple(HOUSING), "area": tuple(AREA), "food": tuple(FOOD), "transport": tuple(TRANSPORT)}
# Whether they would live another way: no, in the parts of flex_on, or in every part.
FLEX = ("keep", "some", "save")


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _one_of(name, value, allowed):
    return [] if value in allowed else [f"{name}: {value!r} is not one of {', '.join(allowed)}"]


def _list_of(name, value, allowed):
    if not isinstance(value, list):
        return [f"{name}: must be a list"]
    bad = [v for v in value if v not in allowed]
    return [f"{name}: {', '.join(map(repr, bad))} is not one of {', '.join(allowed)}"] if bad else []


def _unknown_code(name, code, countries):
    hint = f", use {CODE_HINTS[code]}" if code in CODE_HINTS else ""
    return [] if countries is None or code in countries else [f"{name}: {code!r} is not a country in the data{hint}"]


def _code(name, value, countries):
    if not (isinstance(value, str) and CODE.match(value)):
        return [f"{name}: {value!r} must be an uppercase two-letter code such as BR"]
    return _unknown_code(name, value, countries)


def _codes(answers, countries):
    problems = []
    if not answers.get("nationalities"):
        problems.append("nationalities: list at least one passport")
    for name in CODE_LISTS:
        value = answers.get(name, [])
        if not isinstance(value, list):
            problems.append(f"{name}: must be a list of country codes")
            continue
        bad = [v for v in value if not (isinstance(v, str) and CODE.match(v))]
        if bad:
            problems.append(f"{name}: {', '.join(map(repr, bad))} must be uppercase two-letter codes such as BR")
        for v in value:
            if v not in bad:
                problems += _unknown_code(name, v, countries)
    problems += _code("current_country", answers.get("current_country"), countries)
    if answers.get("reference_country") is not None:
        problems += _code("reference_country", answers["reference_country"], countries)
    return problems


def _importance(answers):
    importance = answers.get("importance")
    if not isinstance(importance, dict):
        return ["importance: must give must, very, nice or none for each category"]
    problems = []
    allowed = category_keys(answers)
    missing = [k for k in allowed if k not in importance]
    if missing:
        problems.append(f"importance: missing for {', '.join(missing)}")
    for k, v in importance.items():
        if k not in allowed:
            problems.append(f"importance: unknown category {k!r}")
        elif not isinstance(v, str) or v not in IMPORTANCE_SHARES:
            problems.append(f"importance.{k}: {v!r} is not one of must, very, nice, none")
    return problems


def _preferences(answers):
    prefs = answers.get("preferences", {})
    if not isinstance(prefs, dict):
        return ["preferences: must be an object"]
    problems = []
    for name, allowed in PREF_ENUMS.items():
        if name in prefs:
            problems += _one_of(f"preferences.{name}", prefs[name], allowed)
    for name, allowed in PREF_LISTS.items():
        if name in prefs:
            problems += _list_of(f"preferences.{name}", prefs[name], allowed)
    for name in ("citizenship_within", "max_flight_hours"):
        v = prefs.get(name)
        if v is not None and (not _is_number(v) or v <= 0):
            problems.append(f"preferences.{name}: must be a positive number or null")
    for name in ("keep_nationality", "health_costs"):
        if name in prefs and not isinstance(prefs[name], bool):
            problems.append(f"preferences.{name}: must be true or false")
    lang = prefs.get("language")
    if lang is not None:
        if not isinstance(lang, dict) or lang.get("mode") not in LANGUAGE_MODES:
            problems.append(f"preferences.language: mode must be one of {', '.join(LANGUAGE_MODES)}")
        elif lang["mode"] == "target" and not lang.get("target"):
            problems.append("preferences.language: target mode needs a target such as es or branch:romance")
    return problems


def _custom(answers):
    customs = answers.get("custom_categories", [])
    if not isinstance(customs, list):
        return ["custom_categories: must be a list"]
    problems = ["custom_categories: at most 2"] if len(customs) > 2 else []
    for c in customs:
        if not isinstance(c, dict) or not c.get("key"):
            problems.append("custom_categories: each needs a key")
        elif c.get("importance") not in IMPORTANCE_SHARES:
            problems.append(f"custom_categories.{c['key']}: importance must be must, very, nice or none")
    return problems


def _household(answers):
    """The numbers of people must be possible and agree with the family answer."""
    problems = []
    for name, low in (("adults", 1), ("children", 0)):
        v = answers.get(name)
        if v is not None and (isinstance(v, bool) or not isinstance(v, int) or not low <= v <= 20):
            problems.append(f"{name}: must be a whole number from {low} to 20, or left out")
    family = answers.get("family")
    if problems or family not in ("single", "married", "married_children", "single_children"):
        return problems
    adults, children = household_size(answers)
    parents = 2 if family.startswith("married") else 1
    if adults < parents:
        return [f"adults: {adults} is too few for family {family}"]
    if family.endswith("_children"):
        if adults == parents and not children:
            return [f"children: 0 does not go with family {family}. Children aged 14 or more count in adults"]
    elif children:
        return [f"children: {children} does not go with family {family}"]
    return []


def _lifestyle(answers):
    style = answers.get("lifestyle")
    if style is None:
        return []
    if not isinstance(style, dict):
        return ["lifestyle: must be an object with housing, area, food, transport and flex"]
    problems = [f"lifestyle: unknown key {k!r}" for k in style if k not in (*LIFESTYLE, "flex", "flex_on")]
    for part, values in (*LIFESTYLE.items(), ("flex", FLEX)):
        if style.get(part) is not None:
            problems += _one_of(f"lifestyle.{part}", style[part], values)
    if style.get("flex_on") is not None:
        problems += (_list_of("lifestyle.flex_on", style["flex_on"], tuple(REFERENCE)) if style.get("flex") == "some"
                     else ["lifestyle.flex_on: only goes with flex some"])
    if problems or _household(answers):
        return problems
    people = sum(household_size(answers))
    if style.get("housing") == "shared_room" and people > 1:
        return [f"lifestyle.housing: shared_room is for one person, {people} move"]
    if style.get("housing") == "own_room" and (people > 2 or household_size(answers)[1]):
        return ["lifestyle.housing: own_room is for one person or a couple, a family needs own_flat"]
    return []


def _time(answers):
    problems, move_by, fixed = [], answers.get("move_by"), answers.get("date_fixed")
    if move_by is not None:
        try:
            last_day(move_by)
        except (ValueError, OverflowError):
            problems.append(f"move_by: {move_by!r} must be a month such as 2027-06, a day such as 2027-06-15, or null "
                            "for open")
    if fixed is not None and not isinstance(fixed, bool):
        problems.append("date_fixed: must be true, false or null")
    elif fixed and answers.get("study"):
        if not (isinstance(answers["study"], dict) and answers["study"].get("start")):
            problems.append("date_fixed: a fixed date needs study.start")
    elif fixed and move_by is None:
        problems.append("date_fixed: a fixed date needs move_by")
    if not isinstance(answers.get("date_reason"), (str, type(None))):
        problems.append("date_reason: must be text")
    return problems


def _study(answers):
    study = answers.get("study")
    if study is None:
        return []
    if not isinstance(study, dict) or not study:
        return [f"study: must be an object with {', '.join(STUDY_NEEDED[:-1])} and {STUDY_NEEDED[-1]}"]
    problems = [f"study: unknown key {k!r}" for k in study if k not in STUDY_KEYS]
    for key, allowed in STUDY_CHOICES.items():
        if key in STUDY_NEEDED or study.get(key) is not None:
            problems += _one_of(f"study.{key}", study.get(key), allowed)
    if study.get("then") is not None and study.get("then") == study.get("lead"):
        problems.append("study.then: must be another one than lead, or left out")
    for key in STUDY_TEXTS:
        value = study.get(key)
        if key == "field" or value is not None:
            if not isinstance(value, str) or not value.strip():
                problems.append(f"study.{key}: must be text")
    others, years, start = (study.get(k) for k in ("other_fields", "work_years", "start"))
    if others is not None and not (isinstance(others, list) and all(isinstance(x, str) for x in others)):
        problems.append("study.other_fields: must be a list of fields")
    if years is not None and (not _is_number(years) or years < 0):
        problems.append("study.work_years: must be a number of years, 0 or more")
    if study.get("learn_first") is not None and not isinstance(study["learn_first"], bool):
        problems.append("study.learn_first: must be true or false")
    if start is not None and not (isinstance(start, str) and MONTH.fullmatch(start)):
        problems.append(f"study.start: {start!r} must be a month such as 2027-09, or left out when open")
    if study.get("funding") == "full":
        importance = answers.get("importance")
        if answers.get("budget_usd") is not None or (isinstance(importance, dict) and importance.get("cost") != "none"):
            problems.append("study.funding: full counts no budget. Leave budget_usd out and set importance.cost to none")
        if study.get("lead") == "budget":
            problems.append("study.lead: a budget does not go with a full scholarship")
    return problems


def validate_live_costs(live, countries):
    """Plain-language problems with live-costs.json; empty when it is usable."""
    if not isinstance(live, dict):
        return ["live-costs.json must hold one object with a country code for each cost"]
    problems = []
    for code, record in live.items():
        usd, made_for = (record.get(k) for k in ("usd_month", "for")) if isinstance(record, dict) else (None, None)
        if code not in countries:
            problems += _unknown_code("live-costs.json", code, countries)
        elif not _is_number(usd) or usd <= 0:
            problems.append(f"{code}.usd_month: must be the USD a month for the whole household, above 0")
        elif not isinstance(made_for, dict) or set(made_for) != {*LIFESTYLE, "adults", "children"} or any(
                made_for[part] not in values for part, values in LIFESTYLE.items()) or any(
                type(made_for[who]) is not int or made_for[who] < least for who, least in (("adults", 1), ("children", 0))):
            problems.append(f"{code}.for: must hold housing, area, food, transport, adults and children, "
                            "with the values of answers.json")
    return problems


def validate_answers(answers, countries=None):
    """Plain-language problems with answers.json; empty when it is usable.
    Country codes are looked up when the known countries are given."""
    if not isinstance(answers, dict):
        return ["answers.json must hold one JSON object"]
    problems = _codes(answers, countries)
    langs = answers.get("languages")
    if not isinstance(langs, list) or not all(isinstance(x, str) for x in langs):
        problems.append("languages: must be a list of language codes such as pt")
    for name, allowed in ENUMS.items():
        problems += _one_of(name, answers.get(name), allowed)
    problems += _list_of("why_move", answers.get("why_move", []), WHY_MOVE)
    if answers.get("invest") is not None:
        problems += _one_of("invest", answers["invest"], INVEST)
    if "persona" in answers:
        problems += _one_of("persona", answers["persona"], PERSONAS)
    if not isinstance(answers.get("assumed", {}), dict):
        problems.append("assumed: must be an object of key to the value a profile put there")
    importance = answers.get("importance")
    no_budget = isinstance(importance, dict) and importance.get("cost") == "none"
    for name in NUMBERS:
        v = answers.get(name)
        if name == "budget_usd" and v is None and no_budget:
            continue
        if name == "budget_usd" and _is_number(v) and v == 0:
            problems.append("budget_usd: must be above 0. Ask what they can spend a month, from whomever it comes")
        elif not _is_number(v) or v < 0:
            problems.append(f"{name}: must be a number of USD, 0 or more")
    for name in BAND_MAXES:
        v = answers.get(name)
        if v is not None and not _is_number(v):
            problems.append(f"{name}: must be a number or null")
    rent = answers.get("rent_now_usd")
    if rent is not None and (not _is_number(rent) or rent < 0):
        problems.append("rent_now_usd: must be a number of USD, 0 or more, or null")
    visit = answers.get("visit_days")
    if visit is not None and not (_is_number(visit) and visit in VISIT_DAYS):
        problems.append(f"visit_days: must be one of {', '.join(map(str, VISIT_DAYS))}, or null")
    if not isinstance(answers.get("religion"), (str, type(None))):
        problems.append("religion: must be a word such as muslim, none or prefer_not")
    return problems + _household(answers) + _lifestyle(answers) + _time(answers) + _study(answers) + _importance(answers) + _preferences(answers) + _custom(answers)


def validate_weights(weights, answers):
    """Plain-language problems with weights.json; empty when it is usable."""
    if not isinstance(weights, dict):
        return ["weights.json must hold one JSON object"]
    customs = answers.get("custom_categories", []) if isinstance(answers, dict) else []
    allowed = set(category_keys(answers if isinstance(answers, dict) else {})) | {f"custom:{c['key']}" for c in customs if isinstance(c, dict) and c.get("key")}
    problems = []
    for k, v in weights.items():
        if k not in allowed:
            problems.append(f"weights: unknown key {k!r}; use the keys weights.json was written with, such as rule_of_law")
        elif not _is_number(v) or v < 0:
            problems.append(f"weights.{k}: must be a number, 0 or more")
    total = sum(v for v in weights.values() if _is_number(v))
    if abs(total - 100) > 1e-6:
        problems.append(f"weights: total is {total:g}, must be 100")
    return problems
