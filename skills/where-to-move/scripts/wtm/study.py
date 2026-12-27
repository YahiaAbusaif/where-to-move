"""What counts for somebody who wants a degree abroad. Everything here needs the key `study` in answers.json.

Scoring and the route check read this module, so it reads only `constants` and `data`."""

import copy
import dataclasses
import datetime

from .constants import AREAS
from .data import band_points, fact, percentile

NO_STUDY_DATA = "no study data here"
LANGUAGE_POINTS = {"widely": 10, "some": 6, "learn": 3, "none": 0}
# (from this many on, points)
WORK_HOURS = ((20, 10), (10, 6), (1, 3), (0, 0))
STAY_MONTHS = ((18, 10), (12, 8), (6, 5), (1, 2), (0, 0))
SCHEME_POINTS = ((2, 10), (1, 7), (0, 0))
# The country counts by its best universities in the field, because a person goes to one of them.
BEST = 3
LEVEL_PERCENTILES = (80, 60, 40, 20)
# Explained in references/study-abroad.md, because nobody else gets them.
STUDY_FLAGS = ("partial:study", "no-known-scholarship", "learn-first", "fees-live", "unknown-fees", "fees-near-budget")
AGE_FROM = {"under_30": 0, "30_44": 30, "45_59": 45, "60_plus": 60}


def settle(answers):
    """A full scholarship pays for living there, so the person's own money says nothing about a country: no budget is
    kept and the cost is not counted. The same object when there is nothing to settle."""
    if (answers.get("study") or {}).get("funding") != "full":
        return answers
    out = copy.deepcopy(answers)
    out.pop("budget_usd", None)
    if isinstance(out.get("importance"), dict):
        out["importance"]["cost"] = "none"
    return out


def no_data(code, study):
    return not (study.get(code) or {}).get("facts")


def study_fact(code, key, ctx):
    return fact(ctx.study.get(code) or {}, key)


def equal(code, answers, ctx):
    """The record of equal treatment when it names a passport of theirs, else None."""
    record = study_fact(code, "equal_treatment", ctx)
    return record if record and set(record["passports"]) & set(answers.get("nationalities", [])) else None


def _no_limits(code, answers, ctx):
    """Whether they may work and stay there without a student permit."""
    return code in answers.get("nationalities", []) or bool((equal(code, answers, ctx) or {}).get("no_limits"))


def _entries(code, answers, ctx):
    """(the languages of teaching they can study in, all of them) at their level, None when not on file."""
    teaching = (equal(code, answers, ctx) or {}).get("teaching") or study_fact(code, "teaching", ctx)
    if teaching is None:
        return None
    every = teaching[answers["study"]["degree"]]
    return [e for e in every if e["language"] in answers.get("languages", [])], every


def offer(code, answers, ctx):
    """How far degrees are taught in a language they can study in: widely, some, learn (only after learning it),
    none, or None when it is not on file."""
    found = _entries(code, answers, ctx)
    if found is None:
        return None
    mine, every = found
    if mine:
        return "widely" if any(e["offer"] == "widely" for e in mine) else "some"
    return "learn" if every and answers["study"].get("learn_first") else "none"


def fees(code, answers, ctx):
    """(low, high) USD a year where the lowest fees start, in a language they can study in. None when not known: also
    for medicine, whose fees are its own, and for an own passport, because citizens pay other fees."""
    found = _entries(code, answers, ctx)
    if found is None or answers["study"].get("field_group") == "medicine":
        return None
    if code in answers.get("nationalities", []) and not equal(code, answers, ctx):
        return None
    mine, every = found
    if not mine and answers["study"].get("learn_first"):
        mine = every
    return min(((e["low"], e["high"]) for e in mine if e["low"] is not None), default=None)


def fees_month(code, answers, ctx):
    """What the fees add to a month. A full scholarship pays them."""
    if answers["study"]["funding"] == "full":
        return 0
    return (fees(code, answers, ctx) or (0, 0))[0] / 12


def eligible(scheme, answers, groups):
    """Whether one of their passports, or the country they live in, may apply. Never the host's own people."""
    rule, codes = scheme["open_to"], set()
    if rule["by"] in ("passport", "either"):
        codes |= set(answers.get("nationalities", []))
    if rule["by"] in ("residence", "either"):
        codes.add(answers.get("current_country"))
    if scheme["hosts"] != "many":
        codes -= set(scheme["hosts"])
    codes -= set(rule["except"])
    if "all" in rule["groups"]:
        return bool(codes)
    members = set(rule["add"]).union(*(groups[g]["members"] for g in rule["groups"]))
    return bool(codes & members)


def _ruled_out(needs, answers):
    """A hard rule of the scheme that their answers do not meet. An answer that is missing rules nothing out."""
    years, area = (answers["study"].get(k) for k in ("work_years", "field_area"))
    return (("min_work_years" in needs and years is not None and years < needs["min_work_years"])
            or ("max_age" in needs and AGE_FROM.get(answers.get("age_band"), 0) > needs["max_age"])
            or ("field_areas" in needs and area is not None and area not in needs["field_areas"]))


def _round_passed(scheme, answers, today):
    """Whether the usual closing month for a fixed start is over."""
    start, months = answers["study"].get("start"), scheme.get("closes_before_start")
    if not start or not answers.get("date_fixed") or months is None:
        return False
    year, month = (int(x) for x in start.split("-"))
    after = year * 12 + month - 1 - months + 1  # the month after the one it closes in
    return today >= datetime.date(after // 12, after % 12 + 1, 1)


def _open_schemes(answers, ctx):
    study = answers["study"]
    return [s for s in ctx.schemes if study["degree"] in s["levels"]
            and (study["funding"] != "full" or s["funding"] == "full")
            and eligible(s, answers, ctx.groups) and not _ruled_out(s["needs"], answers)]


def schemes_for(code, answers, ctx):
    """(the schemes on file they may apply for, those whose round for their start is over)."""
    found = [s for s in _open_schemes(answers, ctx) if s["hosts"] != "many" and code in s["hosts"]]
    late = [s for s in found if _round_passed(s, answers, ctx.today)]
    return [s for s in found if s not in late], late


def _levels(answers, ctx):
    """The mean share of the best universities of each country, in the person's field or over all sciences."""
    if not ctx.universities:
        return {}
    area = answers["study"].get("field_area")
    column, shares = 2 + ctx.universities["areas"].index(area if area in AREAS else "all"), {}
    for row in ctx.universities["universities"]:
        if row[column] is not None:
            shares.setdefault(row[1], []).append(row[column])
    best = {code: sorted(found, reverse=True)[:BEST] for code, found in shares.items()}
    return {code: sum(found) / len(found) for code, found in best.items()}


def _reached(value, bands):
    return None if value is None else next(points for floor, points in bands if value >= floor)


def university_points(code, ctx):
    level = ctx.levels.get(code)
    return None if level is None or not ctx.level_limits else band_points(level, ctx.level_limits)


def parts(code, answers, ctx):
    """{part: (points or None when not known, weight)} of the parts that count for this person."""
    study = answers["study"]
    funding, first = study["funding"], (study["lead"], study.get("then"))
    free, degree = _no_limits(code, answers, ctx), study["degree"]
    stay = (study_fact(code, "stay_after_months", ctx) or {}).get(degree)
    weights = {
        "language": 1,
        "scholarships": {"self": 0, "partial": 1, "full": 2}[funding] + ("scholarship" in first),
        "work": int(funding != "full"),
        "university": 2 if first[0] == "university" else int(bool({"university", "balance", "value"} & set(first))),
        "stay": int(study["after"] != "return"),
    }
    points = {
        "language": LANGUAGE_POINTS.get(offer(code, answers, ctx)),
        "scholarships": _reached(len(schemes_for(code, answers, ctx)[0]), SCHEME_POINTS),
        "work": 10 if free else _reached(study_fact(code, "work_hours", ctx), WORK_HOURS),
        "university": university_points(code, ctx),
        "stay": 10 if free else _reached(stay, STAY_MONTHS),
    }
    return {name: (points[name], weight) for name, weight in weights.items() if weight}


def score(code, answers, ctx):
    """0 to 10, the weighted mean of the parts that are known. None when the language of teaching is not."""
    found = parts(code, answers, ctx)
    if found["language"][0] is None:
        return None
    known = [(points, weight) for points, weight in found.values() if points is not None]
    return sum(points * weight for points, weight in known) / sum(weight for _points, weight in known)


def flags(code, answers, ctx, living):
    """`living` is the living cost a month without fees, None when it is not on file."""
    study, out = answers["study"], []
    if any(points is None for points, _weight in parts(code, answers, ctx).values()):
        out.append("partial:study")
    if study["funding"] != "self" and not schemes_for(code, answers, ctx)[0]:
        out.append("no-known-scholarship")
    if offer(code, answers, ctx) == "learn":
        out.append("learn-first")
    if study["funding"] == "full":
        return out
    asked, budget = fees(code, answers, ctx), answers.get("budget_usd")
    if study.get("field_group") == "medicine":
        out.append("fees-live")
    elif asked is None:
        out.append("unknown-fees")
    elif budget and living is not None and round(living + asked[0] / 12) <= budget < round(living + asked[1] / 12):
        out.append("fees-near-budget")
    return out


def _with_permit(code, country, ctx):
    """The country with its study route as a student meets it: the money of the study facts, and no way to permanent
    residence from the permit alone. What may come after the degree is counted by itself."""
    record = country.get("facts", {}).get("residence_routes")
    if not record or not any(route["type"] == "study" for route in record["value"] or []):
        return country
    funds, routes = study_fact(code, "proof_funds_usd", ctx), []
    for route in record["value"]:
        if route["type"] == "study":
            route = dict(route, leads_to_pr=False, **({} if funds is None else {"min_funds_usd": funds}))
        routes.append(route)
    source = record["source"]
    if funds is not None:
        source += " Money to show for study: " + ctx.study[code]["facts"]["proof_funds_usd"]["source"]
    return dict(country, facts=dict(country["facts"], residence_routes=dict(record, value=routes, source=source)))


def prepare(ctx, answers):
    """The context of this person. The same object without `study`; the loaded data is never changed."""
    if not answers.get("study"):
        return ctx
    countries = {code: _with_permit(code, country, ctx) for code, country in ctx.countries.items()}
    levels = _levels(answers, ctx)
    covered = [level for code, level in levels.items() if not no_data(code, ctx.study)]
    limits = tuple(percentile(covered, p) for p in LEVEL_PERCENTILES) if covered else ()
    return dataclasses.replace(ctx, countries=countries, levels=levels, level_limits=limits)
