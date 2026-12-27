"""Hard filters: "must have" knockouts, the residence route gate, automatic exclusions."""

from .constants import CATEGORY_FACTS, FLOOR_COUNT, FLOOR_LIMITS, LOWEST_THIRD, SERVICE_PASS, TAX_LIMITS
from . import study
from .data import fact, has_fact
from .geo import flight_hours
from .home import homicide_fail
from .languages import language_score
from .scoring import (
    ENTRY_MAX_RANK,
    JUSTICE_FACTS,
    SERVICE_FACTS,
    _capital,
    chosen_justice,
    citizenship_years,
    entry_for,
    household_cost,
    own_majority,
    score_category,
    visit_state,
)
from .taxes import tax_take, tax_text
from .visa import ENTRY_RANK, may_live_in

# Stands for a stay with no known end, longer than any number of months.
NO_END = float("inf")
MONEY_CHECKED = ("digital_nomad", "self_employed", "retirement", "passive_income", "investor")
# The months a planned stay needs at least. A permit that ends before and leads nowhere does not carry it.
STAY_MONTHS = {"3_to_5y": 36, "over_5y": 60}
MINIMUMS = ("min_income_usd_month", "min_funds_usd", "min_investment_usd")
# The route that is the person's own way in, by income source. Neither type looks at savings to fit.
OWN_ROUTE = {"student": "study", "job_seeker": "job_seeker"}
WAY_NAMES = {
    "digital_nomad": "remote worker", "self_employed": "self employed", "retirement": "retirement",
    "passive_income": "passive income", "investor": "investor", "job_seeker": "job search",
    "work_permit": "work permit", "study": "study",
}
# How each minimum of a route is written, and which one comes first for a kind of route.
AMOUNTS = {"min_income_usd_month": "{:,.0f} USD a month", "min_funds_usd": "{:,.0f} USD in savings",
           "min_investment_usd": "{:,.0f} USD"}
ASKED_FIRST = {"investor": ("min_investment_usd", "min_funds_usd", "min_income_usd_month"),
               "study": ("min_funds_usd", "min_income_usd_month"),
               "job_seeker": ("min_funds_usd", "min_income_usd_month"),
               "work_permit": ()}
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


def _first(checks, code, country, answers, ctx):
    """The first reason found, for a category a country can be removed from in several ways."""
    return next((r for r in (check(code, country, answers, ctx) for check in checks) if r), None)


def _entry_level(code, country, answers, ctx):
    level = entry_for(code, answers, ctx)
    allowed = ENTRY_MAX_RANK.get(_prefs(answers).get("entry_max", "easy_visa"), 3)
    if level is not None and ENTRY_RANK[level] > allowed:
        return f"entry needs {level.replace('_', ' ')}, more than you accept"
    return None


def _entry_days(code, country, answers, ctx):
    days = visit_state(code, answers, ctx)
    if isinstance(days, int):
        return f"{days} days allowed, your visits are {answers['visit_days']}"
    return None


def _entry(code, country, answers, ctx):
    return _first((_entry_level, _entry_days), code, country, answers, ctx)


def _residence(code, country, answers, ctx):
    if _need(country, "pr_path") and not fact(country, "pr_path"):
        return "no path to permanent residence"
    return None


CITIZENSHIP_FACTS = ("naturalization_years", "dual_citizenship")


def _citizenship_path(code, country, answers, ctx):
    if _need(country, *CITIZENSHIP_FACTS) and fact(country, "naturalization_years") is None:
        return "no path to citizenship"
    return None


def _citizenship_within(code, country, answers, ctx):
    within = _prefs(answers).get("citizenship_within")
    if within is None or not _need(country, *CITIZENSHIP_FACTS):
        return None
    years = citizenship_years(code, country, answers)
    if years is None:
        return "no path to citizenship"
    return f"citizenship takes {years} years, more than your {within}" if years > within else None


def _keep_nationality(code, country, answers, ctx):
    keep = _prefs(answers).get("keep_nationality")
    if keep and _need(country, *CITIZENSHIP_FACTS) and fact(country, "dual_citizenship") == "no":
        return "dual nationality is not allowed"
    return None


def _citizenship(code, country, answers, ctx):
    checks = (_citizenship_path, _citizenship_within, _keep_nationality)
    return _first(checks, code, country, answers, ctx)


def _cost(code, country, answers, ctx):
    budget = answers.get("budget_usd")
    household = household_cost(code, country, answers, ctx)
    if household is None or not budget:
        return None
    if household > budget:
        what = "cost" if study.cost_words(answers) == "living cost" else "living and fees of"
        return f"{what} {household:,.0f} USD/month for the household is above the {budget:,.0f} budget"
    return None


def _taxes(code, country, answers, ctx):
    take = tax_take(country, answers)
    limit = TAX_LIMITS.get(_prefs(answers).get("taxes", "balanced"))
    if take is None or limit is None or round(take.total) <= limit:
        return None
    return f"taxes take {tax_text(country, answers)}, more than you want ({limit})"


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


def justice_musts(answers):
    """The parts a justice "must have" checks: the chosen ones, corruption alone when none is chosen."""
    return chosen_justice(answers) if _prefs(answers).get("justice") else ["corruption"]


def _justice_unread(country, part):
    return all(fact(country, key) is None for key in JUSTICE_FACTS[part])


def _justice_failures(country, parts):
    """(fact, value) for every index of the given parts that sit in the lowest third."""
    failures = []
    for part in parts:
        values = [(key, fact(country, key)) for key in JUSTICE_FACTS[part] if fact(country, key) is not None]
        if values and all(value <= LOWEST_THIRD[key] for key, value in values):
            failures += values
    return failures


def _justice_reason(country, parts):
    reasons = [f"{JUSTICE_LABELS[key]} {value:g} is {LOWEST_THIRD[key]:g} or lower"
               for key, value in _justice_failures(country, parts)]
    return ", ".join(reasons) or None


def _rule_of_law(code, country, answers, ctx):
    return _justice_reason(country, justice_musts(answers))


def _homicide(code, country, answers, ctx):
    return homicide_fail(country, answers, ctx)


def _war(code, country, answers, ctx):
    if _need(country, "conflict_risk") and fact(country, "conflict_risk") == "active_war":
        return "active war"
    return None


def _safety(code, country, answers, ctx):
    return _first((_homicide, _war), code, country, answers, ctx)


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


RELIGION_FACTS = ("religion_shares", "worship_access", "religious_restrictions")
MAJORITY_ASKED = {"muslim_majority": ("muslim", "Muslim"), "christian_majority": ("christian", "Christian")}


def _religion_env(answers):
    return _prefs(answers).get("religion_env", "practise_freely")


def _asked_majority(code, country, answers, ctx):
    asked = MAJORITY_ASKED.get(_religion_env(answers))
    if asked and _need(country, *RELIGION_FACTS) and fact(country, "religion_shares").get(asked[0], 0) < 0.5:
        return f"not a {asked[1]} majority country"
    return None


def _high_restrictions(code, country, answers, ctx):
    if not _need(country, *RELIGION_FACTS) or fact(country, "religious_restrictions") != "high":
        return None
    own = own_majority(country, answers)
    limited = own and fact(country, "majority_practice_restricted") is True
    if limited or (_religion_env(answers) == "practise_freely" and not own):
        return "high restrictions on religious practice"
    return None


def _no_worship(code, country, answers, ctx):
    if _religion_env(answers) != "practise_freely" or not _need(country, *RELIGION_FACTS):
        return None
    if fact(country, "worship_access").get(answers.get("religion")) == "none":
        return "no place of worship for your faith"
    return None


def _religion(code, country, answers, ctx):
    return _first((_asked_majority, _high_restrictions, _no_worship), code, country, answers, ctx)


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


def _low_services(country, chosen):
    return [s for s in chosen
            if has_fact(country, SERVICE_FACTS[s]) and fact(country, SERVICE_FACTS[s]) < SERVICE_PASS]


def _services_reason(country, chosen):
    low = [f"{s} {fact(country, SERVICE_FACTS[s]):g} is below {SERVICE_PASS}"
           for s in _low_services(country, chosen)]
    return ", ".join(low) or None


def _services(code, country, answers, ctx):
    return _services_reason(country, _prefs(answers).get("services") or [])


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


def _property(code, country, answers, ctx):
    chosen = _prefs(answers).get("ownership") or []
    if "property" in chosen and _need(country, "foreign_property") and fact(country, "foreign_property") == "no":
        return "foreigners cannot buy property"
    return None


def _business(code, country, answers, ctx):
    chosen = _prefs(answers).get("ownership") or []
    if ("business" in chosen and _need(country, "business_without_partner")
            and not fact(country, "business_without_partner")):
        return "a business needs a local partner"
    return None


def _ownership(code, country, answers, ctx):
    return _first((_property, _business), code, country, answers, ctx)


def _study(code, country, answers, ctx):
    if study.offer(code, answers, ctx) in (None, "widely"):
        return None
    return "degrees in a language you can study in are not taught widely"


MUST_CHECKS = {
    "study": _study,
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


# Entry is not here: a spouse on another passport may still need a visa for a visit.
OWN_PASSPORT_PASSES = ("residence", "citizenship")
FREE_MOVEMENT_PASSES = ("residence", "jobs")


def _exempt(key, code, answers, ctx):
    """True when the person's own passport settles this "must have"."""
    passports = answers.get("nationalities", [])
    if key in OWN_PASSPORT_PASSES and code in passports:
        return True
    return key in FREE_MOVEMENT_PASSES and may_live_in(ctx.free_movement, passports, code)


def must_fail(key, code, country, answers, ctx):
    if _exempt(key, code, answers, ctx):
        return None
    return MUST_CHECKS[key](code, country, answers, ctx)


def _justice_check(part):
    return lambda code, country, answers, ctx: _justice_reason(country, [part])


def _service_check(service):
    return lambda code, country, answers, ctx: _services_reason(country, [service])


# The separate reasons a category can remove a country for: the check of each, and the facts it needs.
PARTS = {
    "entry": {"level": (_entry_level, ()), "days": (_entry_days, ())},
    "citizenship": {
        "path": (_citizenship_path, CITIZENSHIP_FACTS),
        "within": (_citizenship_within, CITIZENSHIP_FACTS),
        "keep": (_keep_nationality, CITIZENSHIP_FACTS),
    },
    "rule_of_law": {part: (_justice_check(part), ()) for part in JUSTICE_FACTS},
    "safety": {"homicide": (_homicide, ("homicide_rate",)), "war": (_war, ("conflict_risk",))},
    "religion": {
        "majority": (_asked_majority, RELIGION_FACTS),
        "restrictions": (_high_restrictions, RELIGION_FACTS),
        "worship": (_no_worship, RELIGION_FACTS),
    },
    "services": {s: (_service_check(s), (SERVICE_FACTS[s],)) for s in SERVICE_FACTS},
    "ownership": {
        "property": (_property, ("foreign_property",)),
        "business": (_business, ("business_without_partner",)),
    },
}
# Categories with one reason whose score needs more facts than their "must have" reads.
SINGLE_FACTS = {"jobs": ("foreign_job_openness",), "climate": ("climate",)}


def part_fail(key, part, code, country, answers, ctx):
    """must_fail for one reason of a category; part is None for a category with one reason."""
    if part is None:
        return must_fail(key, code, country, answers, ctx)
    if _exempt(key, code, answers, ctx):
        return None
    return PARTS[key][part][0](code, country, answers, ctx)


def part_unknown(key, part, code, country, answers, ctx):
    """True when a reason that did not fail could not be checked."""
    if _exempt(key, code, answers, ctx):
        return False
    if part is None:
        if key in SINGLE_FACTS:
            return not _need(country, *SINGLE_FACTS[key])
        return must_unknown(key, code, country, answers, ctx)
    if key == "rule_of_law":
        return _justice_unread(country, part)
    if key == "entry":
        unread_days = part == "days" and visit_state(code, answers, ctx) == "unknown"
        return unread_days or entry_for(code, answers, ctx) is None
    return not _need(country, *PARTS[key][part][1])


def reason_facts(key, country, answers, ctx):
    """The facts behind a failed "must have", whose date goes with the removal."""
    if key == "rule_of_law":
        return tuple(name for name, _value in _justice_failures(country, justice_musts(answers)))
    if key == "safety":
        return ("homicide_rate",) if homicide_fail(country, answers, ctx) else ("conflict_risk",)
    if key == "services":
        return tuple(SERVICE_FACTS[s] for s in _low_services(country, _prefs(answers).get("services") or []))
    return CATEGORY_FACTS[key]


def must_unknown(key, code, country, answers, ctx):
    """True when a "must have" that did not fail could not be fully checked."""
    if key == "rule_of_law":
        return any(_justice_unread(country, part) for part in justice_musts(answers))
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


def _too_short(route, answers):
    """Only for permits a person lives on: study and a job search go on into another permit. A stay that a
    profile assumed removes nothing, the way in still says when the permit ends."""
    if (answers.get("assumed") or {}).get("stay") == answers.get("stay"):
        return False
    ends = route.get("max_months")
    return bool(ends and route["type"] in MONEY_CHECKED and not route.get("leads_to_pr")
                and ends < STAY_MONTHS.get(answers.get("stay"), 0))


def ends_too_soon(country, answers):
    """The longest months of the routes that would fit a shorter stay, None when there is none."""
    free = dict(answers, stay="up_to_3y")
    months = [route["max_months"] for route in fact(country, "residence_routes") or []
              if _too_short(route, answers) and _route_result(route, free) != "no"]
    return max(months, default=None)


def _studies(answers):
    """Somebody who goes for a degree, also when they live on other income than a student's."""
    return bool(answers.get("study")) or answers.get("income_source") == "student"


def _route_result(route, answers):
    """How a route fits: yes, near (top of a band only), unknown (no known minimum) or no."""
    passports = answers.get("nationalities", [])
    excluded = route.get("excluded_nationalities") or []
    if passports and all(p in excluded for p in passports):
        return "no"
    if _too_short(route, answers):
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
        return "no" if answers.get("invest") == "no" else money
    if kind in ("job_seeker", "work_permit"):
        return "yes" if src == "job_seeker" or answers.get("need_local_job") == "yes" else "no"
    if kind == "study":
        return "yes" if _studies(answers) else "no"
    return "no"


MADE_FOR = {
    "digital_nomad": (("remote_job", "freelance_business"), "for income from remote work"),
    "self_employed": (("freelance_business",), "for freelancers and business owners"),
    "retirement": (("retired_passive",), "for people who live on a pension or savings"),
    "passive_income": (("retired_passive",), "for people who live on a pension or savings"),
    "study": (("student",), "for students"),
}
HAVE = {"min_income_usd_month": ("monthly_income_usd", "income_band_max", "a month"),
        "min_funds_usd": ("savings_usd", "savings_band_max", "in savings"),
        "min_investment_usd": ("savings_usd", "savings_band_max", "in savings")}


def _miss(route, answers):
    kind, passports = route["type"], answers.get("nationalities", [])
    excluded = route.get("excluded_nationalities") or []
    if passports and all(p in excluded for p in passports):
        return "not open to your passport"
    if _too_short(route, answers):
        return f"ends after {route['max_months']} months, before the stay you plan"
    sources, words = MADE_FOR.get(kind, (None, ""))
    if sources and answers.get("income_source") not in sources and not (kind == "study" and _studies(answers)):
        return words
    if kind in ("job_seeker", "work_permit"):
        return "for somebody who looks for a job there"
    if kind == "investor" and answers.get("invest") == "no":
        return "you said that you would not invest"
    if kind == "retirement" and route.get("min_age") and AGE_TOP.get(answers.get("age_band"), 0) < route["min_age"]:
        return f"from the age of {route['min_age']}"
    asked = []
    for key, (value, band, unit) in HAVE.items():
        if _meets(answers.get(value), answers.get(band), route.get(key)) == "no":
            amount = AMOUNTS[key].format(route[key])
            asked.append(f"asks for {amount}, you have {answers.get(value) or 0:,.0f}{'' if unit in amount else ' ' + unit}")
    return " and ".join(asked)


def route_misses(route, answers):
    """Why a route does not fit, None when it fits or may fit. _route_result alone decides which."""
    if _route_result(route, answers) != "no":
        return None
    return f"{WAY_NAMES.get(route['type'], route['type'])}: {_miss(route, answers)}"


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


def _settled(fits, answers):
    """The fitting routes whose money is known to be enough. While another route may fit, investing alone settles
    nothing for a person who did not say that they would invest."""
    sure = [route for route, result in fits if result == "yes"]
    if answers.get("invest") != "yes" and all(route["type"] == "investor" for route in sure):
        others = any(route["type"] != "investor" for route, _result in fits)
        return [] if others else sure
    return sure


def _funds_out_of_reach(fits, answers):
    """The route-funds flag when every fitting route of the person's own type asks for more savings than they
    have and no fitting money route is within reach, else None. An unknown amount writes no flag. A work permit
    route does not count, because it needs a job offer first."""
    kind = "study" if answers.get("study") else OWN_ROUTE.get(answers.get("income_source"))
    amounts = [route.get("min_funds_usd") for route, _result in fits if route["type"] == kind]
    if not amounts or None in amounts:
        return None
    if any(route["type"] in MONEY_CHECKED and result in ("yes", "near") for route, result in fits):
        return None
    savings, savings_max = answers.get("savings_usd"), answers.get("savings_band_max")
    if _meets(savings, savings_max, min(amounts)) != "no":
        return None
    return f"route-funds:{kind}:{min(amounts):.0f}"


def _study_unknown(fits, answers):
    """A student's study route with no amount on file, when no known amount and no money route is within reach."""
    if not _studies(answers):
        return None
    amounts = [route.get("min_funds_usd") for route, _result in fits if route["type"] == "study"]
    if None not in amounts:
        return None
    if any(route["type"] in MONEY_CHECKED and result in ("yes", "near") for route, result in fits):
        return None
    known = [amount for amount in amounts if amount is not None]
    savings, savings_max = answers.get("savings_usd"), answers.get("savings_band_max")
    if known and _meets(savings, savings_max, min(known)) != "no":
        return None
    return "unknown-minimum:study"


def _ends(months):
    return "" if months == NO_END else f", up to {months} months"


def _way(kind, routes):
    """One kind of route with what the smallest of its routes asks for and when the stay on that one ends. Where
    several ask for the same, or name no amount, the longest stay counts. A work permit names no amount."""
    name, keys = WAY_NAMES.get(kind, kind), ASKED_FIRST.get(kind, MINIMUMS)
    longest = max(route.get("max_months") or NO_END for route in routes)
    if not keys:
        return name if longest == NO_END else f"{name} (up to {longest} months)"
    known = [route for route in routes if any(route.get(key) is not None for key in keys)]
    if not known:
        return f"{name} (amount unknown{_ends(longest)})"
    smallest = min(known, key=lambda route: (next(route[key] for key in keys if route.get(key) is not None),
                                             -(route.get("max_months") or NO_END)))
    asked = " and ".join(AMOUNTS[key].format(smallest[key]) for key in keys if smallest.get(key) is not None)
    return f"{name} ({asked}{_ends(smallest.get('max_months') or NO_END)})"


def ways_in(code, country, answers, agreements=()):
    """In plain words, what the country is listed through: a passport, a short visit, or the routes that
    passed the gate for this person. Empty for a country the person kept although no route fits."""
    if code in answers.get("nationalities", []):
        return ["your passport"]
    if answers.get("stay") == "short_visits":
        return ["short visits"]
    flags = _pass_without_route(code, answers, agreements)
    if flags is not None:
        return ["free movement" if "free-movement" in flags else "spouse's passport"]
    if not has_fact(country, "residence_routes"):
        return ["no route on file"]
    fits = _fitting_routes(country, answers)
    routes = _settled(fits, answers) or [route for route, _result in fits]
    return [_way(kind, [route for route in routes if route["type"] == kind])
            for kind in dict.fromkeys(route["type"] for route in routes)]


def route_text(code, country, answers, agreements=()):
    """The stored source text of the residence routes, None when a passport or short visits settle the gate or
    nothing is on file."""
    if _pass_without_route(code, answers, agreements) is not None or not has_fact(country, "residence_routes"):
        return None
    return country["facts"]["residence_routes"]["source"]


def residence_gate(code, country, answers, agreements=()):
    flags = _pass_without_route(code, answers, agreements)
    if flags is not None:
        return True, flags
    if not has_fact(country, "residence_routes"):
        return True, ["unknown-route"]
    fits = _fitting_routes(country, answers)
    if _settled(fits, answers):
        funds = _funds_out_of_reach(fits, answers) or _study_unknown(fits, answers)
        return True, [funds] if funds else []
    first = {}
    for route, result in fits:
        first.setdefault(result, route["type"])
    labels = (("near", "near-threshold"), ("unknown", "unknown-minimum"))
    flags = [f"{label}:{first[result]}" for result, label in labels if result in first]
    return bool(flags), flags


def _needed_routes(code, country, answers, agreements):
    """The routes that fit when one had to, empty when a passport or short visits settle the gate."""
    if _pass_without_route(code, answers, agreements) is not None or not has_fact(country, "residence_routes"):
        return []
    return [route for route, _result in _fitting_routes(country, answers)]


def _leads_to_pr(route, answers):
    """Nobody knows what an investor route with no amount on file asks for, so it counts only for a person who
    said that they would invest."""
    unsure = (route["type"] == "investor" and answers.get("invest") != "yes"
              and all(route.get(k) is None for k in MINIMUMS))
    return bool(route.get("leads_to_pr")) and not unsure


def route_no_pr(code, country, answers, agreements=()):
    """True when a route had to fit and some do, also with an unknown minimum, but none of those leads to
    permanent residence. Without a yes to investing, an investor route counts only when nothing else fits."""
    fits = _needed_routes(code, country, answers, agreements)
    if answers.get("invest") != "yes":
        fits = [route for route in fits if route["type"] != "investor"] or fits
    return bool(fits) and not any(_leads_to_pr(route, answers) for route in fits)


def fails_for_no_pr(code, country, answers, ctx):
    """Whether a "must have" on residence removes a country because of the way in. A degree that a permit and a job
    can follow keeps it."""
    return (route_no_pr(code, country, answers, ctx.free_movement)
            and not study.after_path(code, country, answers, ctx))


def investor_only(code, country, answers, agreements=()):
    """True when a route had to fit, only investing does, and the person did not say that they would invest."""
    fits = _needed_routes(code, country, answers, agreements)
    return bool(fits) and answers.get("invest") != "yes" and all(route["type"] == "investor" for route in fits)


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
