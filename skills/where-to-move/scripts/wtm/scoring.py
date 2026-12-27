"""Score one country in one category, 0 to 10. None means a needed fact is missing."""

from dataclasses import dataclass, field
import datetime

from .constants import CPI_BANDS, EQUAL_LAW_BANDS, FAITHS, NATIONALITY_YEARS, STABILITY_BANDS, VOICE_BANDS, WGI_RL_BANDS
from . import study
from .data import band_points, fact, has_fact, with_neighbour_costs
from .geo import flight_hours
from .languages import language_score, target_score
from .lifestyle import complete, single_cost
from .taxes import tax_take
from .visa import ENTRY_PREFERENCE, ENTRY_RANK, may_live_in

# The people a family answer stands for when no numbers are given: aged 14 or more, and younger.
HOUSEHOLD = {"married": (2, 0), "married_children": (2, 2), "single_children": (1, 2)}
# The OECD-modified scale: 1 for the first person, then this much for each other one.
NEXT_ADULT, CHILD = 0.5, 0.3


@dataclass
class Context:
    countries: dict
    languages: dict
    matrix: dict
    today: datetime.date
    strength: dict = field(default_factory=dict)
    matrix_date: str = ""
    free_movement: list = field(default_factory=list)
    visa_days: dict = field(default_factory=dict)
    # What was read live for this person, by country: live-costs.json.
    live_costs: dict = field(default_factory=dict)
    # Only read for somebody with `study` in the answers: the facts of study.json by country, the scholarship schemes,
    # the groups of countries they are open to, and the universities.
    study: dict = field(default_factory=dict)
    schemes: list = field(default_factory=list)
    groups: dict = field(default_factory=dict)
    universities: dict = field(default_factory=dict)
    # Worked out by study.prepare: how good the universities of each country are in the person's field, and the limits.
    levels: dict = field(default_factory=dict)
    level_limits: tuple = ()


def make_context(countries, languages, matrix, today, matrix_date="", agreements=(), visa_days=None):
    strength = {}
    for (passport, _dest), level in matrix.items():
        if level in ("visa_free", "on_arrival"):
            strength[passport] = strength.get(passport, 0) + 1
    return Context(with_neighbour_costs(countries), languages, matrix, today, strength, matrix_date, list(agreements), dict(visa_days or {}))


def household_size(answers):
    """(people aged 14 or more, younger children) who move together."""
    adults, children = HOUSEHOLD.get(answers.get("family"), (1, 0))
    if answers.get("children") is not None:
        children = answers["children"]
    elif answers.get("adults") is not None:
        children = 0
    return (adults if answers.get("adults") is None else answers["adults"]), children


def household_multiplier(answers):
    adults, children = household_size(answers)
    return round(1 + NEXT_ADULT * (adults - 1) + CHILD * children, 1)


def live_cost(code, answers, ctx):
    """The monthly cost read live for this household and this lifestyle, None when it was for other answers."""
    record = ctx.live_costs.get(code)
    adults, children = household_size(answers)
    same = dict(complete(answers.get("lifestyle")), adults=adults, children=children)
    return record["usd_month"] if record and record["for"] == same else None


def model_cost(country, answers):
    """Rounded to cents, so that a cost equal to the budget is not above it. None without a cost on file."""
    single = single_cost(country, answers)
    return None if single is None else round(single * household_multiplier(answers), 2)


def living_cost(code, country, answers, ctx):
    """What living there costs a month: the live cost when there is one, else the model. A live cost and
    a cost for a way of living are whole dollars, so that what is shown is also what is held against the budget."""
    live = live_cost(code, answers, ctx)
    cost = model_cost(country, answers) if live is None else live
    whole = cost is not None and (live is not None or answers.get("lifestyle"))
    return round(cost) if whole else cost


def cost_like(code, country, answers, ctx):
    """The code of the neighbour whose prices stand in for the missing ones here, None for a cost of its own."""
    return country.get("cost_like") if live_cost(code, answers, ctx) is None else None


def like_words(code, country, answers, ctx):
    like = cost_like(code, country, answers, ctx)
    return f" (as in {ctx.countries[like]['name']})" if like else ""


def household_cost(code, country, answers, ctx):
    """The one number that is held against the budget: living there, and for a degree a twelfth of a year's fees."""
    cost = living_cost(code, country, answers, ctx)
    return cost if cost is None or not answers.get("study") else round(cost + study.fees_month(code, answers, ctx))


def counted_scores(verified, answers):
    """The verified scores that count. With a lifestyle or fees the cost comes from the monthly amount and not from a score,
    because a score given for another way of living would hide this one."""
    if not answers.get("lifestyle") and not answers.get("study"):
        return verified or {}
    return {code: {k: v for k, v in scores.items() if k != "cost"} for code, scores in (verified or {}).items()}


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


# Each family point a person can pick: the fact it reads and, for a spouse, which one.
FAMILY_FACTS = {
    "birth": ("citizenship_by_birth", None),
    "children": ("children_follow", None),
    "wife": ("spouse_follows", "wife"),
    "husband": ("spouse_follows", "husband"),
}
FAMILY_MET = {"yes": 1, "with_you": 1, "conditional": 0.5, "later": 0.5, "no": 0}
FAMILY_SHARE = 0.3


def chosen_family(answers):
    """The family points the person picked, none when they picked none. A single parent has no spouse points."""
    picked = _prefs(answers).get("family_citizenship") or []
    alone = answers.get("family") == "single_children"
    return [point for point, (_fact, spouse) in FAMILY_FACTS.items() if point in picked and not (alone and spouse)]


def family_points(country, chosen):
    """(share met from 0 to 1 over the known points, the unknown points). The share is None when none is known."""
    met, unknown = [], []
    for point in chosen:
        key, spouse = FAMILY_FACTS[point]
        value = fact(country, key)
        if spouse and value is not None:
            value = value.get(spouse)
        if value is None:
            unknown.append(point)
        else:
            met.append(FAMILY_MET[value])
    return (sum(met) / len(met) if met else None), unknown


def citizenship_years(code, country, answers):
    """Years to citizenship for this person's passports: the general number, or fewer where the law names them."""
    years = fact(country, "naturalization_years")
    special, passports = NATIONALITY_YEARS.get(code, (None, ()))
    if years is None or special is None or not set(passports) & set(answers.get("nationalities", [])):
        return years
    return min(years, special)


def _score_citizenship(code, country, answers, ctx):
    got = _facts(country, "naturalization_years", "dual_citizenship")
    if got is None:
        return None
    years, dual = citizenship_years(code, country, answers), got[1]
    if years is None:
        return 0
    years_part = _band(years, [(lambda y: y <= 5, 5), (lambda y: y <= 8, 4), (lambda y: y <= 10, 3)], 1)
    dual_part = {"yes": 3, "restricted": 1, "no": 0}[dual]
    if ctx.strength:
        strength = ctx.strength.get(code, 0)
        score = years_part + dual_part + (2 if strength >= 150 else 1 if strength >= 100 else 0)
    else:
        score = (years_part + dual_part) * 10 / 8  # no visa table: the strength of a passport is not known
    share = family_points(country, chosen_family(answers))[0]
    if share is None:
        return score
    return (1 - FAMILY_SHARE) * score + FAMILY_SHARE * 10 * share


def _score_cost(code, country, answers, ctx):
    cost = household_cost(code, country, answers, ctx)
    budget = answers.get("budget_usd")
    if cost is None or not budget:
        return None
    r = cost / budget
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
    take = tax_take(country, answers)
    if take is None:
        return None
    pref = _prefs(answers).get("taxes", "balanced")
    if pref == "high_ok":
        return 10
    if pref == "low":
        return _clamp(10 - take.total / 4)
    return _clamp(10 - (take.total - 20) / 2)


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


# Each part of justice and the facts it reads, with the limits each fact is scored against.
JUSTICE_FACTS = {
    "corruption": ("cpi",),
    "same_law": ("wgi_rule_of_law", "equal_law_index"),
    "speech": ("voice_score",),
}
JUSTICE_BANDS = {
    "cpi": CPI_BANDS,
    "wgi_rule_of_law": WGI_RL_BANDS,
    "equal_law_index": EQUAL_LAW_BANDS,
    "voice_score": VOICE_BANDS,
}
LAW_DISAGREE_POINTS = 5


def chosen_justice(answers):
    """The parts of justice the person picked, all three when none."""
    picked = _prefs(answers).get("justice") or list(JUSTICE_FACTS)
    return [part for part in JUSTICE_FACTS if part in picked]


def _fact_points(country, part):
    return [
        band_points(fact(country, key), JUSTICE_BANDS[key])
        for key in JUSTICE_FACTS[part]
        if fact(country, key) is not None
    ]


def justice_parts(country, answers):
    """Points of each chosen part that has data; same_law is the mean of the indexes present."""
    found = {part: _fact_points(country, part) for part in chosen_justice(answers)}
    return {part: sum(points) / len(points) for part, points in found.items() if points}


def _score_rule_of_law(code, country, answers, ctx):
    parts = justice_parts(country, answers)
    return sum(parts.values()) / len(parts) if parts else None


def _score_safety(code, country, answers, ctx):
    got = _facts(country, "homicide_rate", "conflict_risk", "political_stability_pct")
    if got is None:
        return None
    h, conflict, s = got
    h_part = _band(h, [(lambda x: x < 1, 5), (lambda x: x < 2, 4), (lambda x: x < 4, 3), (lambda x: x < 8, 2), (lambda x: x < 20, 1)], 0)
    conflict_part = {"none": 3, "tension": 1, "active_war": 0}[conflict]
    s_part = 2 if s >= STABILITY_BANDS[0] else 1 if s >= STABILITY_BANDS[1] else 0
    return h_part + conflict_part + s_part


SERVICE_FACTS = {
    "healthcare": "healthcare_index",
    "schools": "schools_index",
    "utilities": "utilities_index",
    "transport": "transport_index",
}


def counts_health_costs(answers):
    """True when the person asked for out of pocket costs and healthcare is among the counted services."""
    prefs = _prefs(answers)
    return bool(prefs.get("health_costs")) and "healthcare" in (prefs.get("services") or SERVICE_FACTS)


def _score_services(code, country, answers, ctx):
    chosen = _prefs(answers).get("services") or list(SERVICE_FACTS)
    got = _facts(country, *(SERVICE_FACTS[s] for s in chosen))
    if got is None:
        return None
    values = dict(zip(chosen, got))
    paid = fact(country, "out_of_pocket_pct")
    if counts_health_costs(answers) and paid is not None:
        values["healthcare"] = 0.7 * values["healthcare"] + 0.3 * _clamp(10 - paid / 7)
    return round(sum(values[s] for s in chosen) / len(chosen), 1)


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


ENTRY_POINTS = {"own": 10, "visa_free": 10, "on_arrival": 8, "e_visa": 7, "visa_required": 4, "no_admission": 0}


ENTERS_WITHOUT_VISA = ("visa_free", "on_arrival", "e_visa")
TOO_SHORT_MAX = 5
ENTRY_MAX_RANK = {"visa_free": 1, "on_arrival": 2, "easy_visa": 3}


def _visit_days(level, passport, code, answers, ctx):
    """None when this passport gives enough days or there is nothing to check, "unknown", or the days it gives."""
    visit = answers.get("visit_days")
    if answers.get("stay") != "short_visits" or not visit or level not in ENTERS_WITHOUT_VISA:
        return None
    if may_live_in(ctx.free_movement, [passport], code):
        return None
    days = ctx.visa_days.get((passport, code))
    return "unknown" if days is None else None if days >= visit else days


def _traveller(code, passports, answers, ctx):
    """(sort key, level, days) of the best passport of one person. Level and days always come from the same
    passport. None when no passport is in the table."""
    allowed = ENTRY_MAX_RANK.get(_prefs(answers).get("entry_max", "easy_visa"), 3)
    options = []
    for passport in passports:
        level = "own" if passport == code else ctx.matrix.get((passport, code))
        if level is None:
            continue
        days = _visit_days(level, passport, code, answers, ctx)
        short = isinstance(days, int)
        refused = ENTRY_RANK[level] > allowed
        key = (short or refused, refused, -days if short else 0, days == "unknown",
               ENTRY_PREFERENCE.index(level))
        options.append((key, level, days))
    return min(options, key=lambda option: option[0]) if options else None


def travellers(answers):
    """The passports of each person who has to get in: the spouse counts for short visits only."""
    people = [answers.get("nationalities", [])]
    if answers.get("stay") == "short_visits" and answers.get("spouse_nationalities"):
        people.append(answers["spouse_nationalities"])
    return people


def _entry_choice(code, answers, ctx):
    """(level, days) of the way in. A couple that only visits needs both to get in, so the harder one counts."""
    options = [_traveller(code, passports, answers, ctx) for passports in travellers(answers)]
    hardest = max((option for option in options if option), key=lambda option: option[0], default=None)
    # One person who is not in the table leaves the entry unknown, unless the other is refused anyway.
    if hardest is None or (None in options and not hardest[0][0]):
        return None, None
    return hardest[1:]


def entry_for(code, answers, ctx):
    return _entry_choice(code, answers, ctx)[0]


def visit_state(code, answers, ctx):
    """How the days allowed compare with the length of a short visit: None when they are enough or there is
    nothing to check, "unknown" when the table has no count, else the days, which are too few."""
    return _entry_choice(code, answers, ctx)[1]


def _score_entry(code, country, answers, ctx):
    level = entry_for(code, answers, ctx)
    if level is None:
        return None
    if isinstance(visit_state(code, answers, ctx), int):
        return min(ENTRY_POINTS[level], TOO_SHORT_MAX)
    return ENTRY_POINTS[level]


def _score_culture(code, country, answers, ctx):
    got = _facts(country, "culture_regions")
    chosen = _prefs(answers).get("cultures")
    if got is None or not chosen:
        return None
    regions = got[0]
    if regions[0] in chosen:
        return 10
    return 6 if any(r in chosen for r in regions[1:]) else 0


def _majority(share):
    return 10 if share >= 0.5 else 5 if share >= 0.2 else 2


def own_majority(country, answers):
    """Half the people or more share the person's faith, and they ask to practise it or to live among it."""
    faith = answers.get("religion")
    env = _prefs(answers).get("religion_env", "practise_freely")
    if faith not in FAITHS or env not in ("practise_freely", f"{faith}_majority"):
        return False
    return (fact(country, "religion_shares") or {}).get(faith, 0) >= 0.5


def _score_religion(code, country, answers, ctx):
    got = _facts(country, "religion_shares", "worship_access", "religious_restrictions")
    if got is None:
        return None
    shares, access, restrictions = got
    env = _prefs(answers).get("religion_env", "practise_freely")
    faith = answers.get("religion")
    if env == "muslim_majority":
        score = _majority(shares.get("muslim", 0))
    elif env == "christian_majority":
        score = _majority(shares.get("christian", 0))
    elif faith in access:
        score = {"many": 10, "some": 7, "one": 4, "none": 0}[access[faith]]
    else:
        score = {"none": 10, "some": 6, "high": 3}[restrictions]
    # Restrictions that leave the majority's ordinary worship alone do not cap a person of that faith.
    if own_majority(country, answers) and fact(country, "majority_practice_restricted") is False:
        return score
    cap = {"none": 10, "some": 6, "high": 3}[restrictions]
    return min(score, cap)


def _score_language(code, country, answers, ctx):
    got = _facts(country, "languages")
    if got is None:
        return None
    pref = _prefs(answers).get("language") or {"mode": "speak"}
    if pref.get("mode") == "target" and pref.get("target"):
        return target_score(pref["target"], got[0], ctx.languages)
    return language_score(answers.get("languages", []), got[0], ctx.languages)


NATURE_FACTS = ("coast", "mountains", "forests")


def _score_climate(code, country, answers, ctx):
    prefs = _prefs(answers)
    wanted = prefs.get("climate") or []
    nature = [n for n in prefs.get("nature") or [] if n in NATURE_FACTS]
    if not wanted and not nature:
        return None
    if wanted and not has_fact(country, "climate"):
        return None
    if any(not has_fact(country, n) for n in nature):
        return None
    climate_part = 7 if wanted and set(wanted) & set(fact(country, "climate")) else 0
    nature_part = 3 * sum(1 for n in nature if fact(country, n)) / len(nature) if nature else 0
    if not nature:
        return climate_part * 10 / 7
    if not wanted:
        return nature_part * 10 / 3
    return climate_part + nature_part


def _capital(country):
    cap = (country or {}).get("capital") or {}
    if cap.get("lat") is None or cap.get("lon") is None:
        return None
    return (cap["lat"], cap["lon"])


def _score_distance(code, country, answers, ctx):
    home = _capital(ctx.countries.get(answers.get("current_country")))
    there = _capital(country)
    if home is None or there is None:
        return None
    h = flight_hours(home, there)
    return _band(h, [(lambda x: x <= 2, 10), (lambda x: x <= 4, 8), (lambda x: x <= 6, 6), (lambda x: x <= 9, 3)], 1)


def _score_study(code, country, answers, ctx):
    return study.score(code, answers, ctx)


SCORERS = {
    "study": _score_study,
    "entry": _score_entry,
    "culture": _score_culture,
    "religion": _score_religion,
    "language": _score_language,
    "climate": _score_climate,
    "distance": _score_distance,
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


OWN_PASSPORT_TEN = ("residence", "citizenship")


def score_flags(key, country, answers):
    """Notes on how a computed score was made."""
    if key == "citizenship" and family_points(country, chosen_family(answers))[1]:
        return ["unknown-family-citizenship"]
    if key != "rule_of_law":
        return []
    flags = []
    parts = justice_parts(country, answers)
    if parts and len(parts) < len(chosen_justice(answers)):
        flags.append("partial:rule_of_law")
    if "same_law" in parts:
        points = _fact_points(country, "same_law")
        if max(points) - min(points) >= LAW_DISAGREE_POINTS:
            flags.append("sources-disagree:rule_of_law")
    return flags


def score_category(key, code, country, answers, ctx):
    if key in OWN_PASSPORT_TEN and code in answers.get("nationalities", []):
        return 10
    return SCORERS[key](code, country, answers, ctx)
