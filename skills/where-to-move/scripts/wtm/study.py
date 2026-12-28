"""What counts for somebody who wants a degree abroad. Everything here needs the key `study` in answers.json.

Scoring and the route check read this module, so it reads only `constants` and `data`."""

import copy
import dataclasses
import datetime

from .constants import AREAS
from .data import band_points, fact, percentile

NO_STUDY_DATA = "no study data here"
NOT_TAUGHT = "no degree taught in a language you can study in"
NO_SCHEME = "no scholarship on file is open to you"
ABOVE_BUDGET = "living and fees above what you can spend"
LANGUAGE_POINTS = {"widely": 10, "some": 6, "learn": 3, "none": 0}
# (from this many on, points)
WORK_HOURS = ((20, 10), (10, 6), (1, 3), (0, 0))
STAY_MONTHS = ((18, 10), (12, 8), (6, 5), (1, 2), (0, 0))
SCHEME_POINTS = ((2, 10), (1, 7), (0, 0))
# The country counts by its best universities in the field, because a person goes to one of them.
BEST = 3
LEVEL_PERCENTILES = (80, 60, 40, 20)
# Explained in references/study-abroad.md, because nobody else gets them.
STUDY_FLAGS = ("partial:study", "no-known-scholarship", "learn-first", "fees-live", "unknown-fees", "fees-near-budget",
               "route-after-study")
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


def has_no_limits(code, answers, ctx):
    """Whether they may work and stay there without a student permit."""
    mine = set(answers.get("nationalities", []))
    free = (equal(code, answers, ctx) or {}).get("no_limits")
    return code in mine or (bool(mine & set(free)) if isinstance(free, list) else bool(free))


def _entries(code, answers, ctx):
    """(the languages of teaching they can study in, all of them) at their level, None when not on file."""
    teaching = (equal(code, answers, ctx) or {}).get("teaching") or study_fact(code, "teaching", ctx)
    if teaching is None:
        return None
    every = teaching[answers["study"]["degree"]]
    return [e for e in every if e["language"] in answers.get("languages", [])], every


def teaching_for(code, answers, ctx):
    """The entries they can study in, or every entry when they would learn a language first. None when not on file."""
    found = _entries(code, answers, ctx)
    if found is None:
        return None
    mine, every = found
    return every if not mine and answers["study"].get("learn_first") else mine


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
    """Whether one of their passports, the country they live in, or both, may apply. Never the host's own people, and
    never a passport that the scheme refuses, whatever else they hold."""
    rule = scheme["open_to"]
    passports = set(answers.get("nationalities", []))
    if passports & set(rule.get("refused", ())):
        return False
    out = set(rule["except"]) | (set() if scheme["hosts"] == "many" else set(scheme["hosts"]))
    members = set(rule["add"]).union(*(groups[g]["members"] for g in rule["groups"] if g != "all"))

    def opens(codes):
        left = codes - out
        return bool(left if "all" in rule["groups"] else left & members)
    passport, home = opens(passports), opens({answers.get("current_country")} - {None})
    return {"passport": passport, "residence": home, "either": passport or home, "both": passport and home}[rule["by"]]


def _ruled_out(needs, answers):
    """A hard rule of the scheme that their answers do not meet. An answer that is missing rules nothing out."""
    years, area = (answers["study"].get(k) for k in ("work_years", "field_area"))
    oldest = needs.get("max_age")
    if isinstance(oldest, dict):
        oldest = oldest.get(answers["study"]["degree"])
    return (("min_work_years" in needs and years is not None and years < needs["min_work_years"])
            or (oldest is not None and AGE_FROM.get(answers.get("age_band"), 0) > oldest)
            or ("field_areas" in needs and area is not None and area not in needs["field_areas"]))


def round_passed(scheme, answers, today):
    """Whether the usual closing month for their start is over."""
    start, months = answers["study"].get("start"), scheme.get("closes_before_start")
    if not start or months is None:
        return False
    year, month = (int(x) for x in start.split("-"))
    after = year * 12 + month - 1 - months + 1  # the month after the one it closes in
    return today >= datetime.date(after // 12, after % 12 + 1, 1)


def open_schemes(answers, ctx):
    study = answers["study"]
    return [s for s in ctx.schemes if study["degree"] in s["levels"]
            and (study["funding"] != "full" or s["funding"] == "full")
            and eligible(s, answers, ctx.groups) and not _ruled_out(s["needs"], answers)]


def schemes_for(code, answers, ctx):
    """(the schemes on file they may apply for, those whose round for a fixed start is over)."""
    found = [s for s in open_schemes(answers, ctx) if s["hosts"] != "many" and code in s["hosts"]]
    return split_rounds(found, answers, ctx.today)


def split_rounds(schemes, answers, today):
    """(the schemes that count, those whose round for a fixed start is over)."""
    late = [s for s in schemes if answers.get("date_fixed") and round_passed(s, answers, today)]
    return [s for s in schemes if s not in late], late


def university_rows(answers, ctx):
    """(name, country, share) of every university with a number in the person's field, or over all sciences without
    one, the highest share first."""
    if not ctx.universities:
        return []
    area = answers["study"].get("field_area")
    column = 2 + ctx.universities["areas"].index(area if area in AREAS else "all")
    found = [(row[0], row[1], row[column]) for row in ctx.universities["universities"] if row[column] is not None]
    return sorted(found, key=lambda u: (-u[2], u[0]))


def _levels(answers, ctx):
    """The mean share of the best universities of each country, in the person's field or over all sciences."""
    shares = {}
    for _name, code, share in university_rows(answers, ctx):
        shares.setdefault(code, []).append(share)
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
    free, degree = has_no_limits(code, answers, ctx), study["degree"]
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


def left_out(code, answers, ctx, cost):
    """(count key, reason) when the language of teaching or what leads the decision leaves a country out, else None."""
    study, budget = answers.get("study"), answers.get("budget_usd")
    if not study:
        return None
    if offer(code, answers, ctx) == "none":
        return "study_language", NOT_TAUGHT
    if study["lead"] == "scholarship" and not schemes_for(code, answers, ctx)[0]:
        return "study_scholarship", NO_SCHEME
    if study["lead"] == "budget" and budget and cost is not None and cost > budget:
        return "study_budget", ABOVE_BUDGET
    return None


def after_path(code, country, answers, ctx):
    """Whether a permit after the degree, and then a job, can lead to permanent residence for this person."""
    study = answers.get("study")
    if not study or study["after"] == "return" or not fact(country, "pr_path"):
        return False
    return bool((study_fact(code, "stay_after_months", ctx) or {}).get(study["degree"]))


def _best_first(what, code, cost_points, answers, ctx):
    """One number of the sort key for what they start from, the best the lowest. Unknown comes last."""
    points = {"university": university_points(code, ctx), "budget": cost_points,
              "scholarship": min(2, len(schemes_for(code, answers, ctx)[0]))}
    if what not in points:
        return 0
    return 1 if points[what] is None else -points[what]


def order_key(row, cost_points, answers, ctx):
    """The whole sort key of a ranked country."""
    lead = answers["study"]["lead"]
    then = _best_first(answers["study"].get("then"), row.code, cost_points, answers, ctx)
    if lead in ("balance", "value"):
        return -row.total, then, row.name
    first = _best_first(lead, row.code, cost_points, answers, ctx) if lead == "university" else 0
    return first, then, -row.total, row.name


ORDER_WORDS = {"university": "university level", "scholarship": "the number of scholarships on file",
               "budget": "how far the cost is below the budget"}


def order_words(answers):
    """What the list is ordered by, for the text."""
    lead, then = answers["study"]["lead"], ORDER_WORDS.get(answers["study"].get("then"))
    if lead in ("balance", "value"):
        return ", then ".join(filter(None, ("total", then)))
    return ", then ".join(filter(None, (ORDER_WORDS["university"] if lead == "university" else None, then, "total")))


def _fees_counted(answers):
    study = answers.get("study")
    return bool(study) and study["funding"] != "full" and study.get("field_group") != "medicine"


def cost_words(answers, article=False):
    """What the cost next to the budget stands for."""
    if _fees_counted(answers):
        return "living and fees"
    return "a living cost" if article else "living cost"


def cost_note(code, answers, ctx):
    """Added to a cost that should hold fees and does not."""
    study = answers.get("study")
    if not study or study["funding"] == "full" or fees(code, answers, ctx) is not None:
        return ""
    return " (living only, fees not known)"


def flags(code, answers, ctx, living):
    """`living` is the living cost a month without fees, None when it is not on file."""
    study, out = answers["study"], []
    found = parts(code, answers, ctx)
    # Without the language there is no score at all, which has its own flag.
    if found["language"][0] is not None and any(points is None for points, _weight in found.values()):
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
