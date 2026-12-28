"""What a student sees: the study part of ranking.md and ranking.json, and the words the other files share."""

from .scoring import living_cost
from .study import (
    after_path,
    cost_words,
    equal,
    fees,
    has_no_limits,
    no_data,
    offer,
    open_schemes,
    order_words,
    parts,
    round_passed,
    schemes_for,
    split_rounds,
    study_fact,
    teaching_for,
    university_rows,
)
from .timing import MONTHS

NO_DATA = "no data"
NO_LIMIT = "no limit"
# Zero hours are stored also where a job at the university or in the breaks is allowed.
NO_WORK = "none off campus"
ALWAYS = 168
MANY = "several countries"
SCHEMES_SHOWN = 10
UNIVERSITIES_SHOWN = 20
WORK_WORDS = {"allowed": "allowed", "limited": "limited", "not_allowed": "not allowed", None: "not stated, ask"}
DEGREES = {"bachelor": "Bachelor's", "master": "Master's"}
FUNDING = {"self": "own money", "partial": "part of the money", "full": "full scholarship needed"}
STARTS = {"scholarship": "a scholarship", "budget": "the budget", "university": "the level of the university",
          "balance": "a balance of everything", "value": "good value for the money they pay"}
HEAD = ("Rank", "Country", "Total", "Living a month (USD)", "Fees a year (USD)", "Until graduation (USD)", "Taught in",
        "Schemes you may apply for", "Money to show (USD)", "Work in term", "Stay after",
        "Universities (share in the top 10%)")
MONEY_NOTE = ("A scholarship can replace the money to show. Until graduation counts {} over the usual length of the "
              "degree, without flights, insurance and the permit.")
COUNTED = "living and the lowest fees"
COUNTED_FULL = "living alone, because a full scholarship pays the fees,"
STAY_NOTE = "You want to stay after the degree: a scheme marked \"go home after\" asks you to leave when it ends."
MEDICINE_NOTE = ("Medicine is not in these figures: its fees, its language of teaching and its admission are its own. "
                 "They are looked up live.")
LEVEL_NOTE = ("This measures research in broad fields, not teaching. A university that is not here is not in the data, "
              "which says nothing about it.")


def month_words(start):
    year, month = start.split("-")
    return f"{MONTHS[int(month) - 1]} {year}"


def fees_text(code, answers, ctx):
    asked = fees(code, answers, ctx)
    if asked is None:
        return "not known"
    return f"{asked[0]:,}" if asked[0] == asked[1] else f"{asked[0]:,} to {asked[1]:,}"


def work_text(code, answers, ctx):
    hours = study_fact(code, "work_hours", ctx)
    if has_no_limits(code, answers, ctx) or hours == ALWAYS:
        return NO_LIMIT
    return NO_DATA if hours is None else f"{hours} hours a week" if hours else NO_WORK


def stay_text(code, answers, ctx):
    if has_no_limits(code, answers, ctx):
        return NO_LIMIT
    months = (study_fact(code, "stay_after_months", ctx) or {}).get(answers["study"]["degree"])
    return NO_DATA if months is None else f"{months} months" if months else "no permit for it"


def money_text(code, answers, ctx):
    if has_no_limits(code, answers, ctx):
        return "not asked"
    funds = study_fact(code, "proof_funds_usd", ctx)
    return NO_DATA if funds is None else f"{funds:,.0f}"


def taught_text(code, answers, ctx, how="{} ({})"):
    """The languages they can study in, or all of them when they would learn one first."""
    entries, learn = teaching_for(code, answers, ctx), offer(code, answers, ctx) == "learn"
    if entries is None:
        return NO_DATA
    names = dict.fromkeys(how.format(ctx.languages.get(e["language"], {}).get("name", e["language"]),
                                     "learn it first" if learn else e["offer"]) for e in entries)
    return ", ".join(names) or "none you can study in"


def until_graduation(code, living, answers, ctx):
    """USD for the whole degree, None when the living cost or the length is not on file."""
    years = (study_fact(code, "degree_years", ctx) or {}).get(answers["study"]["degree"])
    if living is None or years is None:
        return None
    asked = None if answers["study"]["funding"] == "full" else fees(code, answers, ctx)
    return round((living * 12 + (asked[0] if asked else 0)) * years)


def _graduation_text(code, living, answers, ctx):
    total = until_graduation(code, living, answers, ctx)
    if total is None:
        return NO_DATA
    known = answers["study"]["funding"] == "full" or fees(code, answers, ctx) is not None
    return f"{total:,}" + ("" if known else " (living only)")


def _goes_home(scheme, answers):
    """Whether to say that the scheme asks its holder to leave. Somebody who returns anyway needs no warning."""
    return bool(scheme.get("return_home")) and answers["study"]["after"] != "return"


def _scheme_name(scheme, answers):
    places = f", {scheme['places']:,} a year" if scheme.get("places") else ""
    work = ", no paid work" if scheme.get("work") == "not_allowed" else ""
    home = ", go home after" if _goes_home(scheme, answers) else ""
    return f"{scheme['name']} ({scheme['funding']}{places}{work}{home})"


def _row(row, answers, ctx):
    code = row.code
    living = living_cost(code, ctx.countries[code], answers, ctx)
    level = ctx.levels.get(code)
    return {"code": code, "name": row.name, "total": row.total, "living": None if living is None else round(living),
            "fees": fees(code, answers, ctx), "fees_text": fees_text(code, answers, ctx),
            "until_graduation": _graduation_text(code, living, answers, ctx),
            "taught": taught_text(code, answers, ctx), "schemes": [s["key"] for s in schemes_for(code, answers, ctx)[0]],
            "schemes_text": ", ".join(_scheme_name(s, answers) for s in schemes_for(code, answers, ctx)[0]) or "none on file",
            "money": money_text(code, answers, ctx), "work": work_text(code, answers, ctx),
            "stay": stay_text(code, answers, ctx), "universities": None if level is None else round(level, 1)}


def _where(code, result, ctx):
    """Where the country of a university stands in this ranking."""
    place = next((i for i, row in enumerate(result.ranked, 1) if row.code == code), None)
    if place:
        return f"number {place}"
    if no_data(code, ctx.study):
        out = next((r.reason for r in result.removed if r.code == code and r.reason.startswith(("on your", "your current"))),
                   None)
        return out or "no study data, I can look it up"
    return next((r.reason for r in result.removed if r.code == code), "not enough data yet")


def report(result, answers, ctx):
    """The key `study` of ranking.json, None for everybody else."""
    study = answers.get("study")
    if not study:
        return None
    covered = [code for code in ctx.study if not no_data(code, ctx.study)]
    found = {code: schemes_for(code, answers, ctx) for code in covered}
    late, closed = {}, {}
    for code, (now, passed) in found.items():
        for scheme in passed:
            late.setdefault(scheme["name"], []).append(ctx.countries[code]["name"])
        for scheme in now:
            if round_passed(scheme, answers, ctx.today):
                closed.setdefault(scheme["name"], []).append(ctx.countries[code]["name"])
    many, passed = split_rounds([s for s in open_schemes(answers, ctx) if s["hosts"] == "many"], answers, ctx.today)
    late.update((s["name"], [MANY]) for s in passed)
    closed.update((s["name"], [MANY]) for s in many if round_passed(s, answers, ctx.today))
    # The live search starts from this table, so what they or the route check took out does not fill it.
    gone = {code for key in ("blacklist", "route_failed", "too_late") for code in answers.get(key) or []}
    best = [u for u in university_rows(answers, ctx) if u[1] not in gone][:UNIVERSITIES_SHOWN]
    top = [scheme for row in result.ranked[:SCHEMES_SHOWN] for scheme in schemes_for(row.code, answers, ctx)[0]]
    level = "university" in (study["lead"], study.get("then"))
    return {
        "covered": len(covered),
        "with_scheme": sum(1 for now, _late in found.values() if now),
        "many": many,
        "next_round": [{"name": name, "countries": where} for name, where in late.items()],
        "closed_now": [{"name": name, "countries": where} for name, where in closed.items()],
        "rows": [_row(row, answers, ctx) for row in result.ranked],
        "schemes": list({s["key"]: s for s in top}.values()),
        "universities": [{"name": name, "country": ctx.countries[code]["name"], "share": share,
                          "place": _where(code, result, ctx)}
                         for name, code, share in best] if level else [],
    }


def _closes(scheme):
    months = scheme.get("closes_before_start")
    return "" if months is None else f" (usually closes {months} months before the start)"


def _table(head, rows):
    return ["| " + " | ".join(head) + " |", "| " + " | ".join("---" for _ in head) + " |",
            *("| " + " | ".join(str(cell) for cell in row) + " |" for row in rows), ""]


def section(found, answers):
    """The section of ranking.md. `found` is the report."""
    if found is None:
        return []
    study, count = answers["study"], found["with_scheme"]
    words = order_words(answers)
    lines = ["## Study", "",
             f"{DEGREES[study['degree']]} in {study['field']}, funding: {FUNDING[study['funding']]}, starting from: "
             f"{STARTS[study['lead']]}.",
             f"Ordered by {words}. {count} of {found['covered']} countries with study data "
             f"{'has' if count == 1 else 'have'} a scholarship on file that you may apply for. Grades and language are "
             "checked live."]
    if found["many"]:
        lines.append("Schemes across many countries: " + ", ".join(
            s["name"] + (" (go home after)" if _goes_home(s, answers) else "") + _closes(s) for s in found["many"]) + ".")
    if found["next_round"]:
        names = ", ".join(f"{s['name']} ({', '.join(s['countries'])})" for s in found["next_round"])
        lines.append(f"Next round, closed for {month_words(study['start'])}: {names}.")
    if found["closed_now"]:
        names = ", ".join(f"{s['name']} ({', '.join(s['countries'])})" for s in found["closed_now"])
        lines.append(f"Usually closed by now for {month_words(study['start'])}, a later start reaches the next round: "
                     f"{names}.")
    if study.get("field_group") == "medicine":
        lines.append(MEDICINE_NOTE)
    lines.append("")
    if found["rows"]:
        lines += _table(HEAD, [(i, r["name"], f"{r['total']:g}", NO_DATA if r["living"] is None else f"{r['living']:,}",
                                r["fees_text"], r["until_graduation"], r["taught"], r["schemes_text"], r["money"],
                                r["work"], r["stay"], NO_DATA if r["universities"] is None else r["universities"])
                               for i, r in enumerate(found["rows"], 1)])
        lines += [MONEY_NOTE.format(COUNTED_FULL if study["funding"] == "full" else COUNTED), ""]
        if study["after"] == "stay" and any("go home after" in r["schemes_text"] for r in found["rows"]):
            lines += [STAY_NOTE, ""]
    if found["schemes"]:
        lines += [f"### Scholarships in the first {min(SCHEMES_SHOWN, len(found['rows']))}", ""]
        lines += _table(("Scheme", "Pays", "Does not pay", "Asks for", "Work alongside", "Awards a year", "Closes", "Link"),
                        [(s["name"], s["covers"], s["not_covered"], s["conditions"], WORK_WORDS[s.get("work")], s.get("places") or "not published",
                          "not on file" if s.get("closes_before_start") is None else
                          f"about {s['closes_before_start']} months before the start", s["link"])
                         for s in found["schemes"]])
    if found["universities"]:
        lines += ["### Universities by level", ""]
        lines += _table(("University", "Country", "Share in the top 10%", "In this ranking"),
                        [(u["name"], u["country"], u["share"], u["place"]) for u in found["universities"]])
        lines += [LEVEL_NOTE, ""]
    return lines


def _dated(code, key, ctx, answers):
    record = (ctx.study.get(code) or {}).get("facts", {}).get(key)
    if equal(code, answers, ctx):
        record = ctx.study[code]["facts"]["equal_treatment"]
    return f", {record['date']}, {record['tier']}" if record else ""


def figures(code, answers, ctx):
    """The points of each part behind the study score, with what is stored."""
    level = ctx.levels.get(code)
    names = ", ".join(s["name"] for s in schemes_for(code, answers, ctx)[0]) or "none on file"
    behind = {
        "language": taught_text(code, answers, ctx, "{} {}") + _dated(code, "teaching", ctx, answers),
        "scholarships": names,
        "work": work_text(code, answers, ctx) + _dated(code, "work_hours", ctx, answers),
        "university": NO_DATA if level is None else f"{level:.1f}% in the top 10%",
        "stay": stay_text(code, answers, ctx) + _dated(code, "stay_after_months", ctx, answers),
    }
    return "; ".join(f"{name} {'no data' if points is None else format(points, 'g')} ({behind[name]})"
                     for name, (points, _weight) in parts(code, answers, ctx).items())


def cost_parts(row, answers, ctx):
    """"living 1,500 and fees 250, " when fees are in the cost, else nothing."""
    if cost_words(answers) != "living and fees" or fees(row.code, answers, ctx) is None or row.cost is None:
        return ""
    living = round(living_cost(row.code, ctx.countries[row.code], answers, ctx))
    return f"living {living:,} and fees {row.cost - living:,} a month, "


def compared_rows(code, answers, ctx):
    """The rows of comparison.md. The home country is where they study now or not at all, so it gets no number."""
    if not answers.get("study"):
        return
    home = answers.get("reference_country") or answers.get("current_country")
    for label, text in (("Fees a year (USD)", fees_text), ("Work in term", work_text),
                        ("Stay after the degree", stay_text), ("Money to show (USD)", money_text)):
        here = NO_DATA if no_data(home, ctx.study) else text(home, answers, ctx)
        yield label, text(code, answers, ctx), here, "not compared"


def after_words(code, country, answers, ctx):
    """How somebody on a student permit gets permanent residence there, None when no way is known."""
    return "after study and a job" if after_path(code, country, answers, ctx) else None
