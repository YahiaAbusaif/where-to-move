"""Compare a country with the person's home country: the safety limit and two flags."""

from .data import fact
from .scoring import SERVICE_FACTS, score_category

FIXED_LIMIT = 8
FULL_SCORE = 10
# For each safety_limit, the homicide rate a country may reach when the home rate is r.
LIMITS = {
    "same": lambda r: max(r * 1.25, r + 0.5),
    "less_ok": lambda r: max(r * 2, r + 1),
}
BASICS = ("rule_of_law", "safety", "services")
# The reasons for leaving that can put a country out. Not cost, jobs or climate: from a poorer country
# nearly everything costs more, and that is no reason to stay.
LEAVING = ("health", "schools", "services", "safety", "rule_of_law")
# Every category a flag can compare. why_move reasons without a fact below are category names.
COMPARED = BASICS + ("climate",)
# Reasons compared on one number, with True when a lower number is the gain.
REASON_FACTS = {
    "cost": ("cost_single_usd", True),
    "health": (SERVICE_FACTS["healthcare"], False),
    "schools": (SERVICE_FACTS["schools"], False),
}


def reference_code(answers):
    return answers.get("reference_country") or answers.get("current_country")


def reference(answers, ctx):
    return ctx.countries.get(reference_code(answers))


def homicide_fail(country, answers, ctx):
    """Reason text when the homicide rate is over the person's limit, else None."""
    rate = fact(country, "homicide_rate")
    if rate is None:
        return None
    mode = answers.get("preferences", {}).get("safety_limit", "fixed")
    home = reference(answers, ctx)
    base = None if home is None else fact(home, "homicide_rate")
    if mode == "fixed" or base is None:
        return f"homicide rate {rate} per 100,000 is {FIXED_LIMIT} or more" if rate >= FIXED_LIMIT else None
    failed = rate >= base if mode == "safer" else rate > round(LIMITS[mode](base), 6)
    if not failed:
        return None
    lives_there = reference_code(answers) == answers.get("current_country")
    where = "where you live" if lives_there else home["name"]
    return f"{rate:g} homicides per 100,000, {where} has {base:g}"


def _score(key, code, country, scores, answers, ctx):
    value = scores[key] if key in scores else score_category(key, code, country, answers, ctx)
    return None if value is None else round(float(value), 2)


def reference_scores(answers, ctx, verified=None):
    """The home country's own scores under the same answers, empty when it is not in the data."""
    home = reference(answers, ctx)
    if home is None:
        return {}
    code = reference_code(answers)
    own = (verified or {}).get(code, {})
    return {key: _score(key, code, home, own, answers, ctx) for key in COMPARED}


def _compared(reason, code, country, scores, answers, ctx, base):
    """(label, the number there, the number at home) for one reason for leaving, None when one is missing."""
    home = reference(answers, ctx)
    if reason in REASON_FACTS:
        there, here = (fact(c, REASON_FACTS[reason][0]) for c in (country, home))
        # Healthcare coverage is stored 0 to 10 and read as 0 to 100.
        factor = 10 if reason == "health" else 1
        label = "healthcare" if reason == "health" else reason
    else:
        there, here = _score(reason, code, country, scores, answers, ctx), base.get(reason)
        factor, label = 1, f"{reason.replace('_', ' ')} score"
    if there is None or here is None:
        return None
    return label, round(there * factor, 2), round(here * factor, 2)


def no_better_than_home(code, country, scores, answers, ctx, base):
    """(reason text, the reasons for leaving it names) when the country is no better than home on more than
    half of what the person is leaving for, else None. A reason without both numbers, or that home already
    has the full score for, does not count."""
    home = reference(answers, ctx)
    if home is None or code == reference_code(answers):
        return None
    counted, worse, named = 0, [], []
    for reason in dict.fromkeys(answers.get("why_move", [])):
        if reason not in LEAVING or _home_is_full(reason, home, base):
            continue
        found = _compared(reason, code, country, scores, answers, ctx, base)
        if found is None:
            continue
        counted += 1
        label, there, here = found
        if there <= here:
            worse.append(f"{label} {there:g} against {here:g}")
            named.append(reason)
    if len(worse) * 2 <= counted:
        return None
    return f"no better than {home['name']} on most of what you are leaving for: {', '.join(worse)}", named


def _home_is_full(reason, home, base):
    if reason not in REASON_FACTS:
        return base.get(reason) == FULL_SCORE
    key, lower_is_better = REASON_FACTS[reason]
    return not lower_is_better and fact(home, key) == FULL_SCORE


def home_flags(code, country, scores, answers, ctx, base=None):
    """Flags for a country that is no step up from home. `scores` holds its verified scores; `base` is
    reference_scores, passed in so a ranking computes it once. A missing number writes no flag."""
    home = reference(answers, ctx)
    if home is None or code == reference_code(answers):
        return []
    if base is None:
        base = reference_scores(answers, ctx)

    def no_higher(key):
        value = _score(key, code, country, scores, answers, ctx)
        return value is not None and base.get(key) is not None and value <= base[key]

    def fact_no_better(key, lower_is_better):
        here, there = fact(home, key), fact(country, key)
        if here is None or there is None:
            return False
        return there >= here if lower_is_better else there <= here

    flags = ["not-above-home"] if all(no_higher(key) for key in BASICS) else []
    for reason in answers.get("why_move", []):
        # At home the person may work anyway, so a move for jobs has nothing to compare.
        if reason == "jobs":
            continue
        # Where home already has the full score nothing can be higher, so there is nothing to say.
        if _home_is_full(reason, home, base):
            continue
        if fact_no_better(*REASON_FACTS[reason]) if reason in REASON_FACTS else no_higher(reason):
            flags.append(f"no-gain:{reason}")
    return flags
