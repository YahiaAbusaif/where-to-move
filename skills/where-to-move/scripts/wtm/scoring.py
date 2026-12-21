"""Score one country in one category, 0 to 10. None means a needed fact is missing."""

from dataclasses import dataclass, field
import datetime

from .data import fact, has_fact

HOUSEHOLD = {"single": 1.0, "married": 1.5, "married_children": 2.1}


@dataclass
class Context:
    countries: dict
    languages: dict
    matrix: dict
    today: datetime.date
    strength: dict = field(default_factory=dict)


def make_context(countries, languages, matrix, today):
    strength = {}
    for (passport, _dest), level in matrix.items():
        if level in ("visa_free", "on_arrival"):
            strength[passport] = strength.get(passport, 0) + 1
    return Context(countries, languages, matrix, today, strength)


def household_multiplier(family):
    return HOUSEHOLD.get(family, 1.0)


def _clamp(x):
    return max(0.0, min(10.0, x))


def _band(value, bands, default=0):
    """bands: list of (test, points) checked in order."""
    for test, points in bands:
        if test(value):
            return points
    return default


def _facts(country, *keys):
    values = [fact(country, k) for k in keys]
    return None if any(not has_fact(country, k) for k in keys) else values


def _prefs(answers):
    return answers.get("preferences", {})


def _score_residence(code, country, answers, ctx):
    got = _facts(country, "pr_path")
    if got is None:
        return None
    if not got[0]:
        return 0
    years = fact(country, "pr_years")
    if years is None:
        return 5
    return _band(years, [(lambda y: y <= 3, 10), (lambda y: y <= 5, 8), (lambda y: y <= 8, 5)], 3)


def _score_citizenship(code, country, answers, ctx):
    got = _facts(country, "naturalization_years", "dual_citizenship")
    if got is None:
        return None
    years, dual = got
    if years is None:
        return 0
    years_part = _band(years, [(lambda y: y <= 5, 5), (lambda y: y <= 8, 4), (lambda y: y <= 10, 3)], 1)
    dual_part = {"yes": 3, "restricted": 1, "no": 0}[dual]
    strength = ctx.strength.get(code, 0)
    strength_part = 2 if strength >= 150 else 1 if strength >= 100 else 0
    return years_part + dual_part + strength_part


def _score_cost(code, country, answers, ctx):
    got = _facts(country, "cost_single_usd")
    budget = answers.get("budget_usd")
    if got is None or not budget:
        return None
    r = got[0] * household_multiplier(answers.get("family")) / budget
    return _band(
        r,
        [
            (lambda x: x <= 0.5, 10),
            (lambda x: x <= 0.6, 9),
            (lambda x: x <= 0.7, 8),
            (lambda x: x <= 0.8, 7),
            (lambda x: x <= 0.9, 6),
            (lambda x: x <= 1.0, 5),
            (lambda x: x <= 1.15, 3),
            (lambda x: x <= 1.3, 1),
        ],
        0,
    )


def _score_taxes(code, country, answers, ctx):
    got = _facts(country, "tax_revenue_pct_gdp")
    if got is None:
        return None
    t = got[0]
    pref = _prefs(answers).get("taxes", "balanced")
    if pref == "low":
        return _clamp(10 - (t - 10) / 3)
    if pref == "high_ok":
        return 10
    if 15 <= t <= 30:
        return 10
    distance = 15 - t if t < 15 else t - 30
    return _clamp(10 - distance / 2)


def _score_economy(code, country, answers, ctx):
    got = _facts(country, "currency_change_5y_pct", "inflation_pct")
    if got is None:
        return None
    c, i = got
    currency = _band(c, [(lambda x: x >= -5, 5), (lambda x: x >= -15, 4), (lambda x: x >= -30, 3), (lambda x: x >= -50, 1)], 0)
    inflation = _band(i, [(lambda x: x < 5, 5), (lambda x: x < 10, 4), (lambda x: x < 20, 3)], 0)
    return 2 * min(currency, inflation)


def _score_jobs(code, country, answers, ctx):
    got = _facts(country, "foreign_job_openness", "unemployment_pct")
    if got is None:
        return None
    o, u = got
    return 3 * o + _band(u, [(lambda x: x < 5, 4), (lambda x: x < 8, 3), (lambda x: x < 12, 2), (lambda x: x < 20, 1)], 0)


def _score_rule_of_law(code, country, answers, ctx):
    got = _facts(country, "cpi")
    if got is None:
        return None
    p = got[0]
    cpi_part = _band(
        p,
        [(lambda x: x >= 80, 6), (lambda x: x >= 70, 5), (lambda x: x >= 60, 4), (lambda x: x >= 50, 3), (lambda x: x >= 40, 2), (lambda x: x >= 31, 1)],
        0,
    )
    w = fact(country, "wjp_rule_of_law")
    if w is None:
        return cpi_part * 10 / 6
    wjp_part = _band(w, [(lambda x: x >= 0.75, 4), (lambda x: x >= 0.65, 3), (lambda x: x >= 0.55, 2), (lambda x: x >= 0.45, 1)], 0)
    return cpi_part + wjp_part


def _score_safety(code, country, answers, ctx):
    got = _facts(country, "homicide_rate", "conflict_risk", "political_stability_pct")
    if got is None:
        return None
    h, conflict, s = got
    h_part = _band(h, [(lambda x: x < 1, 5), (lambda x: x < 2, 4), (lambda x: x < 4, 3), (lambda x: x < 8, 2), (lambda x: x < 20, 1)], 0)
    conflict_part = {"none": 3, "tension": 1, "active_war": 0}[conflict]
    s_part = 2 if s >= 60 else 1 if s >= 30 else 0
    return h_part + conflict_part + s_part


SERVICE_FACTS = {
    "healthcare": "healthcare_index",
    "schools": "schools_index",
    "utilities": "utilities_index",
    "transport": "transport_index",
}


def _score_services(code, country, answers, ctx):
    chosen = _prefs(answers).get("services") or list(SERVICE_FACTS)
    got = _facts(country, *(SERVICE_FACTS[s] for s in chosen))
    if got is None:
        return None
    return round(sum(got) / len(got), 1)


def _ownership_parts(country, chosen):
    parts = {}
    if "property" in chosen:
        if not has_fact(country, "foreign_property"):
            return None
        parts["property"] = {"free": 10, "restricted": 5, "no": 0}[fact(country, "foreign_property")]
    if "business" in chosen:
        if not has_fact(country, "business_without_partner"):
            return None
        parts["business"] = 10 if fact(country, "business_without_partner") else 0
    return parts


def _score_ownership(code, country, answers, ctx):
    chosen = _prefs(answers).get("ownership") or ["property", "business"]
    parts = _ownership_parts(country, chosen)
    if parts is None:
        return None
    return sum(parts.values()) / len(parts)


SCORERS = {
    "residence": _score_residence,
    "citizenship": _score_citizenship,
    "cost": _score_cost,
    "taxes": _score_taxes,
    "economy": _score_economy,
    "jobs": _score_jobs,
    "rule_of_law": _score_rule_of_law,
    "safety": _score_safety,
    "services": _score_services,
    "ownership": _score_ownership,
}


def score_category(key, code, country, answers, ctx):
    return SCORERS[key](code, country, answers, ctx)
