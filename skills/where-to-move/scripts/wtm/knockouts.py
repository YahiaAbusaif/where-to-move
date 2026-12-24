"""Hard filters: "must have" knockouts, the residence route gate, automatic exclusions."""

from .constants import CATEGORY_FACTS, FLOOR_COUNT, FLOOR_LIMITS, LOWEST_THIRD
from .data import fact, has_fact
from .geo import flight_hours
from .home import homicide_fail
from .languages import language_score
from .scoring import (
    JUSTICE_FACTS,
    SERVICE_FACTS,
    _capital,
    chosen_justice,
    entry_for,
    household_multiplier,
    own_majority,
    score_category,
    visit_state,
)
from .visa import ENTRY_RANK, may_live_in

ENTRY_MAX_RANK = {"visa_free": 1, "on_arrival": 2, "easy_visa": 3}
MONEY_CHECKED = ("digital_nomad", "self_employed", "retirement", "passive_income", "investor")
MINIMUMS = ("min_income_usd_month", "min_funds_usd", "min_investment_usd")
AGE_TOP = {"under_30": 29, "30_44": 44, "45_59": 59, "60_plus": 120}
FLOOR_LABELS = {
    "political_stability_pct": "political stability",
    "wgi_rule_of_law": "rule of law",
    "healthcare_index": "healthcare coverage",
    "utilities_index": "utilities",
}


def _prefs(answers):
    return answers.get("preferences", {})


def _need(country, *keys):
    return all(has_fact(country, k) for k in keys)


def _entry(code, country, answers, ctx):
    level = entry_for(code, answers, ctx)
    allowed = ENTRY_MAX_RANK.get(_prefs(answers).get("entry_max", "easy_visa"), 3)
    if level is not None and ENTRY_RANK[level] > allowed:
        return f"entry needs {level.replace('_', ' ')}, more than you accept"
    days = visit_state(code, answers, ctx)
    if isinstance(days, int):
        return f"{days} days allowed, your visits are {answers['visit_days']}"
    return None


def _residence(code, country, answers, ctx):
    if _need(country, "pr_path") and not fact(country, "pr_path"):
        return "no path to permanent residence"
    return None


def _citizenship(code, country, answers, ctx):
    if not _need(country, "naturalization_years", "dual_citizenship"):
        return None
    years = fact(country, "naturalization_years")
    prefs = _prefs(answers)
    if years is None:
        return "no path to citizenship"
    within = prefs.get("citizenship_within")
    if within is not None and years > within:
        return f"citizenship takes {years} years, more than your {within}"
    if prefs.get("keep_nationality") and fact(country, "dual_citizenship") == "no":
        return "dual nationality is not allowed"
    return None


def _cost(code, country, answers, ctx):
    budget = answers.get("budget_usd")
    if not _need(country, "cost_single_usd") or not budget:
        return None
    household = fact(country, "cost_single_usd") * household_multiplier(answers.get("family"))
    if household > budget:
        return f"cost {household:,.0f} USD/month for the household is above the {budget:,.0f} budget"
    return None


def _taxes(code, country, answers, ctx):
    if not _need(country, "tax_revenue_pct_gdp"):
        return None
    t = fact(country, "tax_revenue_pct_gdp")
    pref = _prefs(answers).get("taxes", "balanced")
    if (pref == "low" and t > 25) or (pref == "balanced" and t > 35):
        return f"tax revenue is {t}% of GDP, higher than you want"
    return None


def _economy(code, country, answers, ctx):
    score = score_category("economy", code, country, answers, ctx)
    return "currency collapse or very high inflation" if score == 0 else None


def _jobs(code, country, answers, ctx):
    if _need(country, "foreign_job_openness") and fact(country, "foreign_job_openness") == 0:
        return "local job market is closed to foreigners"
    return None


JUSTICE_LABELS = {
    "cpi": "corruption index",
    "wgi_rule_of_law": "rule of law score",
    "equal_law_index": "equality before the law index",
    "voice_score": "freedom to speak score",
}


def _justice_musts(answers):
    """The parts a justice "must have" checks: the chosen ones, corruption alone when none is chosen."""
    return chosen_justice(answers) if _prefs(answers).get("justice") else ["corruption"]


def _justice_failures(country, answers):
    """(fact, value) for every index of the checked parts that sit in the lowest third."""
    failures = []
    for part in _justice_musts(answers):
        values = [(key, fact(country, key)) for key in JUSTICE_FACTS[part] if fact(country, key) is not None]
        if values and all(value <= LOWEST_THIRD[key] for key, value in values):
            failures += values
    return failures


def _rule_of_law(code, country, answers, ctx):
    reasons = [f"{JUSTICE_LABELS[key]} {value:g} is {LOWEST_THIRD[key]:g} or lower"
               for key, value in _justice_failures(country, answers)]
    return ", ".join(reasons) or None


def _safety(code, country, answers, ctx):
    reason = homicide_fail(country, answers, ctx)
    if reason:
        return reason
    if _need(country, "conflict_risk") and fact(country, "conflict_risk") == "active_war":
        return "active war"
    return None


def _culture(code, country, answers, ctx):
    score = score_category("culture", code, country, answers, ctx)
    return "culture is not one you chose" if score == 0 else None


def restricted_majority(country, answers):
    """The majority faith is theirs and the state limits its ordinary worship. When that was never read, high
    restrictions count for a person who asks to practise freely."""
    if not _need(country, "religion_shares", "worship_access", "religious_restrictions"):
        return False
    if not own_majority(country, answers):
        return False
    limited = fact(country, "majority_practice_restricted")
    if limited is None:
        env = _prefs(answers).get("religion_env", "practise_freely")
        return env == "practise_freely" and fact(country, "religious_restrictions") == "high"
    return limited


def _religion(code, country, answers, ctx):
    if not _need(country, "religion_shares", "worship_access", "religious_restrictions"):
        return None
    env = _prefs(answers).get("religion_env", "practise_freely")
    shares = fact(country, "religion_shares")
    if env == "muslim_majority" and shares.get("muslim", 0) < 0.5:
        return "not a Muslim majority country"
    if env == "christian_majority" and shares.get("christian", 0) < 0.5:
        return "not a Christian majority country"
    own = own_majority(country, answers)
    if fact(country, "religious_restrictions") == "high":
        limited = own and fact(country, "majority_practice_restricted") is True
        if limited or (env == "practise_freely" and not own):
            return "high restrictions on religious practice"
    if env == "practise_freely" and fact(country, "worship_access").get(answers.get("religion")) == "none":
        return "no place of worship for your faith"
    return None


def _language(code, country, answers, ctx):
    if not _need(country, "languages"):
        return None
    pref = _prefs(answers).get("language") or {"mode": "speak"}
    mode = pref.get("mode", "speak")
    if mode == "learn_any":
        return None
    if mode == "target":
        score = score_category("language", code, country, answers, ctx)
        return None if score == 10 else f"{pref.get('target')} is not spoken there"
    score = language_score(answers.get("languages", []), fact(country, "languages"), ctx.languages)
    if mode == "speak" and score < 8:
        return "none of your languages is widely spoken"
    if mode == "close" and score < 6:
        return "no language there is close to one you speak"
    return None


def _low_services(country, answers):
    chosen = _prefs(answers).get("services") or []
    return [s for s in chosen if has_fact(country, SERVICE_FACTS[s]) and fact(country, SERVICE_FACTS[s]) < 4]


def _services(code, country, answers, ctx):
    low = [f"{s} {fact(country, SERVICE_FACTS[s]):g} is below 4" for s in _low_services(country, answers)]
    return ", ".join(low) or None


def _climate(code, country, answers, ctx):
    wanted = _prefs(answers).get("climate") or []
    if wanted and _need(country, "climate") and not set(wanted) & set(fact(country, "climate")):
        return "climate is not one you chose"
    return None


def _distance(code, country, answers, ctx):
    limit = _prefs(answers).get("max_flight_hours")
    home = _capital(ctx.countries.get(answers.get("current_country")))
    there = _capital(country)
    if limit is None or home is None or there is None:
        return None
    hours = flight_hours(home, there)
    return f"about {hours:.1f} hours by air, more than {limit}" if hours > limit else None


def _ownership(code, country, answers, ctx):
    chosen = _prefs(answers).get("ownership") or []
    if "property" in chosen and _need(country, "foreign_property") and fact(country, "foreign_property") == "no":
        return "foreigners cannot buy property"
    if "business" in chosen and _need(country, "business_without_partner") and not fact(country, "business_without_partner"):
        return "a business needs a local partner"
    return None


MUST_CHECKS = {
    "entry": _entry,
    "residence": _residence,
    "citizenship": _citizenship,
    "cost": _cost,
    "taxes": _taxes,
    "economy": _economy,
    "jobs": _jobs,
    "rule_of_law": _rule_of_law,
    "safety": _safety,
    "culture": _culture,
    "religion": _religion,
    "language": _language,
    "services": _services,
    "climate": _climate,
    "distance": _distance,
    "ownership": _ownership,
}


OWN_PASSPORT_PASSES = ("entry", "residence", "citizenship")
FREE_MOVEMENT_PASSES = ("residence", "jobs")


def must_fail(key, code, country, answers, ctx):
    passports = answers.get("nationalities", [])
    if key in OWN_PASSPORT_PASSES and code in passports:
        return None
    if key in FREE_MOVEMENT_PASSES and may_live_in(ctx.free_movement, passports, code):
        return None
    return MUST_CHECKS[key](code, country, answers, ctx)


def reason_facts(key, country, answers, ctx):
    """The facts behind a failed "must have", whose date goes with the removal."""
    if key == "rule_of_law":
        return tuple(name for name, _value in _justice_failures(country, answers))
    if key == "safety":
        return ("homicide_rate",) if homicide_fail(country, answers, ctx) else ("conflict_risk",)
    if key == "services":
        return tuple(SERVICE_FACTS[s] for s in _low_services(country, answers))
    return CATEGORY_FACTS[key]


def must_unknown(key, code, country, answers, ctx):
    """True when a "must have" that did not fail could not be fully checked."""
    if key == "rule_of_law":
        return any(all(fact(country, f) is None for f in JUSTICE_FACTS[p]) for p in _justice_musts(answers))
    return score_category(key, code, country, answers, ctx) is None


def _meets(value, band_max, minimum):
    if minimum is None:
        return "yes"
    if (value or 0) >= minimum:
        return "yes"
    if band_max is not None and band_max >= minimum:
        return "near"
    return "no"


def _combine(*results):
    if "no" in results:
        return "no"
    return "near" if "near" in results else "yes"


def _route_result(route, answers):
    """How a route fits: yes, near (top of a band only), unknown (no known minimum) or no."""
    passports = answers.get("nationalities", [])
    excluded = route.get("excluded_nationalities") or []
    if passports and all(p in excluded for p in passports):
        return "no"
    src = answers.get("income_source")
    income = _meets(answers.get("monthly_income_usd"), answers.get("income_band_max"), route.get("min_income_usd_month"))
    savings, savings_max = answers.get("savings_usd"), answers.get("savings_band_max")
    funds = _meets(savings, savings_max, route.get("min_funds_usd"))
    investment = _meets(savings, savings_max, route.get("min_investment_usd"))
    money = _combine(income, funds, investment)
    kind = route["type"]
    if kind in MONEY_CHECKED and all(route.get(k) is None for k in MINIMUMS):
        money = "unknown"
    if kind == "digital_nomad":
        return money if src in ("remote_job", "freelance_business") else "no"
    if kind == "self_employed":
        return money if src == "freelance_business" else "no"
    if kind in ("retirement", "passive_income"):
        if src != "retired_passive":
            return "no"
        if kind == "retirement" and route.get("min_age") and AGE_TOP.get(answers.get("age_band"), 0) < route["min_age"]:
            return "no"
        return money
    if kind == "investor":
        return money
    if kind in ("job_seeker", "work_permit"):
        return "yes" if src == "job_seeker" or answers.get("need_local_job") == "yes" else "no"
    if kind == "study":
        return "yes" if src == "student" else "no"
    return "no"


def _pass_without_route(code, answers, agreements):
    """Flags when a passport or short visits settle the gate, None when a route must fit."""
    passports = answers.get("nationalities", [])
    spouse = answers.get("spouse_nationalities", [])
    if answers.get("stay") == "short_visits" or code in passports:
        return []
    if may_live_in(agreements, passports, code):
        return ["free-movement"]
    if code in spouse or may_live_in(agreements, spouse, code):
        return ["family-route"]
    return None


def _fitting_routes(country, answers):
    results = [(route, _route_result(route, answers)) for route in fact(country, "residence_routes")]
    return [(route, result) for route, result in results if result != "no"]


def residence_gate(code, country, answers, agreements=()):
    flags = _pass_without_route(code, answers, agreements)
    if flags is not None:
        return True, flags
    if not has_fact(country, "residence_routes"):
        return True, ["unknown-route"]
    first = {}
    for route, result in _fitting_routes(country, answers):
        first.setdefault(result, route["type"])
    if "yes" in first:
        return True, []
    labels = (("near", "near-threshold"), ("unknown", "unknown-minimum"))
    flags = [f"{label}:{first[result]}" for result, label in labels if result in first]
    return bool(flags), flags


def route_no_pr(code, country, answers, agreements=()):
    """True when a route had to fit and none with a known minimum leads to permanent residence."""
    if _pass_without_route(code, answers, agreements) is not None or not has_fact(country, "residence_routes"):
        return False
    fits = _fitting_routes(country, answers)
    return not any(route.get("leads_to_pr") and result in ("yes", "near") for route, result in fits)


def _below_floor(country):
    return [key for key, limit in FLOOR_LIMITS.items()
            if fact(country, key) is not None and fact(country, key) < limit]


def quality_floor(country):
    """Reason text when enough basics are below the limit, else None. A missing number never counts."""
    low = [f"{FLOOR_LABELS[key]} {fact(country, key):g} (limit {FLOOR_LIMITS[key]:g})"
           for key in _below_floor(country)]
    return "lowest fifth of the world on " + ", ".join(low) if len(low) >= FLOOR_COUNT else None


def _exclusion(country):
    """(reason, facts behind it) when the country is proposed for exclusion, else None."""
    if fact(country, "conflict_risk") == "active_war":
        return "active war", ("conflict_risk",)
    if fact(country, "sanctions_daily_life"):
        return "sanctions that affect daily life", ("sanctions_daily_life",)
    if fact(country, "collapsed_services"):
        return "state services have collapsed", ("collapsed_services",)
    floor = quality_floor(country)
    return (floor, tuple(_below_floor(country))) if floor else None


def proposed_exclusions(countries):
    found = ((code, _exclusion(countries[code])) for code in sorted(countries))
    return [(code, exclusion[0]) for code, exclusion in found if exclusion]


def exclusion_facts(country):
    exclusion = _exclusion(country)
    return exclusion[1] if exclusion else ()
