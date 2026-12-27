"""Compare a country with the person's home country: the safety limit, the rule on countries that are no better,
and two flags."""

import math
from typing import NamedTuple

from .constants import TOP_FIFTH
from .data import fact, percentile
from .scoring import household_cost, score_category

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
# Reasons compared on one fact: the fact, the label, and what the stored number is multiplied by to read as it does
# in comparison.md.
REASON_FACTS = {
    "cost": ("cost_single_usd", "living cost", 1),
    "health": ("healthcare_index", "healthcare", 10),
    "schools": ("schools_index", "schools", 1),
    "services": ("utilities_index", "power, water and internet", 10),
}
TOP_PERCENTILE = 80
# A list the rule on countries no better than home leaves shorter than this says which reason made it short.
FEW = 10


class Home(NamedTuple):
    """What every country is compared with, computed once for a ranking."""

    # The home country's own scores under the same answers, empty when it is not in the data.
    scores: dict
    # For each reason for leaving, the number where the world's top fifth starts.
    top_fifth: dict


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


def home_numbers(answers, ctx, verified=None):
    home = reference(answers, ctx)
    if home is None:
        return Home({}, {})
    code = reference_code(answers)
    own = (verified or {}).get(code, {})
    scores = {key: _score(key, code, home, own, answers, ctx) for key in COMPARED}
    return Home(scores, {r: _top_fifth(r, answers, ctx) for r in answers.get("why_move", []) if r in LEAVING})


def _top_fifth(reason, answers, ctx):
    """Where the world's top fifth starts, as compared() shows the number. A score is cut over all countries under
    the same answers."""
    if reason in REASON_FACTS:
        key, _label, factor = REASON_FACTS[reason]
        return round(TOP_FIFTH[key] * factor, 2)
    scores = [_score(reason, code, country, {}, answers, ctx) for code, country in ctx.countries.items()]
    known = [score for score in scores if score is not None]
    return percentile(known, TOP_PERCENTILE) if known else math.inf


def compared(reason, code, country, scores, answers, ctx, base):
    """(label, the number there, the number at home) for one reason for leaving, None when one is missing."""
    if reason == "cost":
        (_key, label, factor), home = REASON_FACTS[reason], reference(answers, ctx)
        there = household_cost(code, country, answers, ctx)
        here = home and household_cost(reference_code(answers), home, answers, ctx)
    elif reason in REASON_FACTS:
        key, label, factor = REASON_FACTS[reason]
        there, here = (fact(c, key) for c in (country, reference(answers, ctx)))
    else:
        there, here = _score(reason, code, country, scores, answers, ctx), base.scores.get(reason)
        label, factor = f"{reason.replace('_', ' ')} score", 1
    if there is None or here is None:
        return None
    return label, round(there * factor, 2), round(here * factor, 2)


def _no_better(reason, there, here, base):
    """At or below home and below the world's top fifth, because 84 against 88 at home is no reason to stay."""
    return there <= here and there < base.top_fifth[reason]


def no_better_than_home(code, country, scores, answers, ctx, base):
    """(reason text, the reasons for leaving it names) when the country is no better than home on more than
    half of what the person is leaving for, else None. A reason without both numbers does not count."""
    home = reference(answers, ctx)
    if home is None or code == reference_code(answers):
        return None
    counted, worse, named = 0, [], []
    for reason in dict.fromkeys(answers.get("why_move", [])):
        found = compared(reason, code, country, scores, answers, ctx, base) if reason in LEAVING else None
        if found is None:
            continue
        counted += 1
        label, there, here = found
        if _no_better(reason, there, here, base):
            worse.append(f"{label} {there:g} against {here:g}")
            named.append(reason)
    if len(worse) * 2 <= counted:
        return None
    return f"no better than {home['name']} on most of what you are leaving for: {', '.join(worse)}", named


def short_list_reason(listed, left_out, exempt, answers, ctx, base, verified):
    """For a list the rule left short: how many it left out, the reason for leaving that, taken out of why_move,
    makes the list longest, and how long it then is. None for a list that is long enough or that the rule did not
    touch. The reason is None when no single one helps. `exempt` holds the codes the rule never removes."""
    if not left_out or len(listed) >= FEW:
        return None

    def length_without(reason):
        others = dict(answers, why_move=[r for r in answers["why_move"] if r != reason])
        return sum(1 for code in (*listed, *left_out) if code in exempt or not no_better_than_home(
            code, ctx.countries[code], verified.get(code, {}), others, ctx, base))

    lengths = {r: length_without(r) for r in dict.fromkeys(answers["why_move"]) if r in LEAVING}
    best = max(lengths, key=lengths.get)
    helps = lengths[best] > len(listed)
    return {"left_out": len(left_out), "reason": best if helps else None,
            "listed": lengths[best] if helps else len(listed)}


def _gains_nothing(reason, code, country, scores, answers, ctx, base):
    """True when the country does no better than home on a reason they gave. False when a number is missing."""
    # At home the person may work anyway, so a move for jobs has nothing to compare.
    if reason == "jobs":
        return False
    found = compared(reason, code, country, scores, answers, ctx, base)
    if found is None:
        return False
    _label, there, here = found
    if reason in LEAVING:
        return _no_better(reason, there, here, base)
    if reason == "cost":
        return there >= here
    # Where home already has the climate they want nothing can be higher, so there is nothing to say.
    return there <= here and here != FULL_SCORE


def home_flags(code, country, scores, answers, ctx, base=None):
    """Flags for a country that is no step up from home. `scores` holds its verified scores; `base` is
    home_numbers, passed in so a ranking computes it once. A missing number writes no flag."""
    if reference(answers, ctx) is None or code == reference_code(answers):
        return []
    if base is None:
        base = home_numbers(answers, ctx)

    def no_higher(key):
        value = _score(key, code, country, scores, answers, ctx)
        return value is not None and base.scores.get(key) is not None and value <= base.scores[key]

    flags = ["not-above-home"] if all(no_higher(key) for key in BASICS) else []
    return flags + [f"no-gain:{reason}" for reason in answers.get("why_move", [])
                    if _gains_nothing(reason, code, country, scores, answers, ctx, base)]
