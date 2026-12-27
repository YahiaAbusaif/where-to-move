"""Rank every country for one person and write the workspace outputs."""

from dataclasses import asdict, dataclass, field
import json

from .constants import CATEGORY_FACTS, CUSTOM_PASS, category_keys
from .data import fact, fact_date, months_between, old_facts, write_text
from .fit import assumes, fit, fit_lines
from . import study, study_report
from .home import REASON_FACTS, home_flags, home_numbers, no_better_than_home, short_list_reason
from .knockouts import (
    ends_too_soon,
    exclusion_facts,
    fails_for_no_pr,
    investor_only,
    must_fail,
    must_unknown,
    proposed_exclusions,
    reason_facts,
    residence_gate,
    restricted_majority,
    route_no_pr,
    ways_in,
)
from .lifestyle import general_prices
from .scoring import (
    FAMILY_FACTS,
    JUSTICE_FACTS,
    OWN_PASSPORT_TEN,
    SERVICE_FACTS,
    chosen_family,
    chosen_justice,
    counts_health_costs,
    entry_for,
    counted_scores,
    household_cost,
    household_multiplier,
    household_size,
    live_cost,
    cost_like,
    like_words,
    living_cost,
    score_category,
    score_flags,
    travellers,
    visit_state,
)
from .timing import deadline, time_lines
from .visa import NO_TABLE, may_live_in

START = "<!-- rank.py start -->"
END = "<!-- rank.py end -->"
NO_COUNTRY = "No country passed all the filters."
ROUTE_FIRST = 'The route check comes first, so countries counted under route_gate may also fail a "must have".'
TOP = 10
WITHIN_SHOWN = 5
# How many points the first country within the budget may be behind the first ranked one and still lead.
CLOSE = 20
LOWEST_SHOWN = 3
# How the reasons for leaving that can put a country out are written.
REASON_WORDS = {"health": "healthcare", "schools": "schools", "services": "power, water and internet",
                "safety": "safety", "rule_of_law": "corruption and rule of law"}
# For a way in that leads to no permanent residence: the most "residence" can score, and the part of
# "citizenship" that is left, because years on a stay that cannot last rarely count.
NO_PR_RESIDENCE = 2
NO_PR_CITIZENSHIP = 0.5
# A degree that a permit and a job can follow: the most "residence" can score, because both still have to be found.
AFTER_STUDY_RESIDENCE = 6
NO_PR_REASON = "no route that fits you leads to permanent residence"


@dataclass
class Row:
    code: str
    name: str
    total: float
    scores: dict
    flags: list = field(default_factory=list)
    ways: list = field(default_factory=list)
    # Living cost a month for their household, None when it is not on file.
    cost: int = None


@dataclass
class Removal:
    code: str
    name: str
    reason: str
    info_date: str


@dataclass
class RankResult:
    run_date: str
    ranked: list
    removed: list
    knockout_counts: dict
    no_data: list
    # The first ranked countries within the budget; None when the section does not apply.
    within_budget: list = None
    budget_usd: float = None
    # When nothing is within the budget: the ranked countries with the lowest living cost.
    lowest_cost: list = field(default_factory=list)
    # Whether within_budget is shown before the ranking, and the line that says so.
    budget_first: bool = None
    budget_line: str = None
    # Removals of automatic exclusions the person had kept, by any other filter.
    kept_out: list = field(default_factory=list)
    # When the rule on countries no better than home leaves a short list: see short_list_reason.
    home_rule: dict = None
    # Who the living cost is counted for.
    household: str = None


def facts_used(key, answers):
    if key == "services":
        chosen = answers.get("preferences", {}).get("services") or list(SERVICE_FACTS)
        used = tuple(SERVICE_FACTS[s] for s in chosen if s in SERVICE_FACTS)
        return used + ("out_of_pocket_pct",) if counts_health_costs(answers) else used
    if key == "rule_of_law":
        return tuple(f for part in chosen_justice(answers) for f in JUSTICE_FACTS[part])
    if key == "citizenship":
        family = tuple(dict.fromkeys(FAMILY_FACTS[p][0] for p in chosen_family(answers)))
        return CATEGORY_FACTS[key] + family
    return CATEGORY_FACTS[key]


def _compared_facts(reasons, answers):
    """The facts behind the reasons for leaving that a "no better than home" removal names."""
    return [f for r in reasons
            for f in (REASON_FACTS[r][:1] if r in REASON_FACTS else facts_used(r, answers))]


def _first_date(country, facts, fallback):
    return next((d for d in (fact_date(country, f) for f in facts) if d), fallback)


def _is_stale(date, today):
    return bool(date) and months_between(date, today) > 18


def _nationality_flags(code, country, answers):
    """A country that limits a second nationality, for a person who wants to keep theirs."""
    wanted = (answers.get("preferences", {}).get("keep_nationality")
              and answers.get("importance", {}).get("citizenship", "none") != "none"
              and code not in answers.get("nationalities", []))
    value = fact(country, "dual_citizenship")
    return [f"dual-citizenship:{value}"] if wanted and value in ("restricted", "no") else []


def _family_point_flags(code, country, answers):
    """A family citizenship point they picked that comes later or not at all."""
    if code in answers.get("nationalities", []):
        return []
    flags = []
    for point in chosen_family(answers):
        key, spouse = FAMILY_FACTS[point]
        value = fact(country, key)
        if spouse and value is not None:
            value = value.get(spouse)
        if value in ("later", "no"):
            flags.append(f"family-citizenship:{point}:{value}")
    return flags


def household_words(answers):
    adults, children = household_size(answers)
    younger = f" and {children} younger" if children else ""
    return (f"{adults} aged 14 or more{younger}, living cost counted as {household_multiplier(answers):g} times "
            "one person")


def _without_permanence(key, value, no_pr):
    if not no_pr or value is None:
        return value
    if key == "residence":
        return min(value, NO_PR_RESIDENCE)
    return value * NO_PR_CITIZENSHIP if key == "citizenship" else value


def category_points(key, code, country, answers, ctx, no_pr):
    """The score of a category, held back when the way in leads to no permanent residence."""
    value = score_category(key, code, country, answers, ctx)
    if key == "residence" and no_pr and value is not None and study.after_path(code, country, answers, ctx):
        # A path from the first day is one for other permits, so after a degree its length is not known.
        return min(AFTER_STUDY_RESIDENCE, 5 if fact(country, "pr_years") == 0 else value)
    return _without_permanence(key, value, no_pr)


def _study_flags(code, country, answers, ctx):
    living = living_cost(code, country, answers, ctx)
    old = [name for name, record in ctx.study[code]["facts"].items() if _is_stale(record["date"], ctx.today)]
    return [f"stale:{name}" for name in old] + study.flags(code, answers, ctx, living)


def _nothing_picked(key, answers):
    """True when the person named nothing to compare the category with, so no data is not the reason."""
    prefs = answers.get("preferences", {})
    if key == "culture":
        return not prefs.get("cultures")
    return key == "climate" and not prefs.get("climate") and not prefs.get("nature")


def _within_budget(ranked, answers):
    """Only for a budget that is a wish, and only when one of the first 10 is above it."""
    budget = answers.get("budget_usd")
    if not budget or answers.get("importance", {}).get("cost") not in ("very", "nice"):
        return None
    if not any(row.cost is not None and row.cost > budget for row in ranked[:TOP]):
        return None
    found = [_budget_row(i, row) for i, row in enumerate(ranked, 1) if row.cost is not None and row.cost <= budget]
    return found[:WITHIN_SHOWN]


def _budget_row(rank_number, row):
    return {"rank": rank_number, "code": row.code, "name": row.name, "total": row.total, "cost": row.cost}


def which_list_first(ranked, answers):
    """(True when the countries within the budget are shown before the ranking, the line that says which list comes
    first and why). For a list that _within_budget gives a section."""
    budget, first = answers["budget_usd"], ranked[0]
    if (answers.get("study") or {}).get("lead") == "university":
        return False, "The ranking comes first: you start from the level of the universities."
    within = next(((i, r) for i, r in enumerate(ranked, 1) if r.cost is not None and r.cost <= budget), None)
    if within and within[0] == 1:
        return False, "The ranking comes first: its first country is within the budget."
    if answers.get("income_source") == "job_seeker":
        return False, "The ranking comes first: pay from a job there decides the budget."
    if not within:
        return False, "The ranking comes first."
    number, row = within
    if round(first.total - row.total, 1) <= CLOSE:
        return True, (f"This list comes first: it starts with {row.total:g} points against {first.total:g} for the "
                      "first ranked country.")
    top = ranked[:TOP]
    cost, name = min(((r.cost, r.name) for r in top if r.cost is not None), key=lambda c: c[0])
    return False, (f"The ranking comes first. The first country within {budget:,.0f} USD is number {number} of "
                   f"{len(ranked)}, with {row.total:g} points against {first.total:g}. The lowest {study.cost_words(answers)} among "
                   f"the first {'ten' if len(top) == TOP else len(top)} is {cost:,} USD ({name}).")


def _lowest_cost(ranked):
    priced = [(row.cost, i, row) for i, row in enumerate(ranked, 1) if row.cost is not None]
    return [_budget_row(i, row) for _cost, i, row in sorted(priced, key=lambda p: p[:2])[:LOWEST_SHOWN]]


def _score_row(code, country, answers, weights, ctx, verified, custom, customs, base, flags, no_pr):
    scores = {}
    for key in list(category_keys(answers)) + [f"custom:{c['key']}" for c in customs]:
        if not weights.get(key):
            continue
        if code in verified and key in verified[code]:
            scores[key] = float(verified[code][key])
            continue
        if key.startswith("custom:"):
            value = custom.get(key.split(":", 1)[1], {}).get(code)
        else:
            value = category_points(key, code, country, answers, ctx, no_pr)
            used = facts_used(key, answers)
            for f in used:
                if _is_stale(fact_date(country, f), ctx.today):
                    flags.append(f"stale:{f}")
            old = {k for _c, k, _y in old_facts({code: country}, ctx.today)}
            flags.extend(f"old-data:{f}" for f in used if f in old)
            # An own passport scores 10 without reading these facts, so it gets no note about them.
            if not (key in OWN_PASSPORT_TEN and code in answers.get("nationalities", [])):
                flags.extend(score_flags(key, country, answers))
            if key == "cost" and must_fail("cost", code, country, answers, ctx):
                flags.append("over-budget")
            if (key == "cost" and answers.get("lifestyle") and value is not None and general_prices(country)
                    and live_cost(code, answers, ctx) is None):
                flags.append("general-prices")
        if value is None:
            scores[key] = 5.0
            if not _nothing_picked(key, answers):
                flags.append(f"missing:{key}")
        else:
            scores[key] = round(float(value), 2)
    zone = fact(country, "short_stay_zone")
    free = all(code in p or may_live_in(ctx.free_movement, p, code) for p in travellers(answers))
    if answers.get("stay") == "short_visits" and zone and not free:
        flags.append(f"shared-90-180:{zone}" if zone == "schengen" else f"shared-90:{zone}")
    if cost_like(code, country, answers, ctx):
        flags.append(f"cost-like:{country['cost_like']}")
    flags.extend(_nationality_flags(code, country, answers))
    flags.extend(_family_point_flags(code, country, answers))
    days = visit_state(code, answers, ctx)
    if days is not None:
        flags.append("unknown-visa-length" if days == "unknown" else f"short-visa:{days}")
    flags.extend(home_flags(code, country, verified.get(code, {}), answers, ctx, base))
    if deadline(answers) and answers.get("date_fixed") and code in (answers.get("too_late") or []):
        flags.append("too-late")
    if investor_only(code, country, answers, ctx.free_movement):
        flags.append("investor-only")
    if no_pr and (weights.get("residence") or weights.get("citizenship")):
        flags.append("route-after-study" if study.after_path(code, country, answers, ctx) else "route-no-pr")
    if answers.get("study"):
        flags.extend(_study_flags(code, country, answers, ctx))
    total = round(sum(weights[k] * s / 10 for k, s in scores.items()), 1)
    ways = ways_in(code, country, answers, ctx.free_movement)
    cost = household_cost(code, country, answers, ctx)
    return Row(code, country["name"], total, scores, flags, ways, None if cost is None else round(cost))


def setup(answers, ctx, verified=None):
    """What every country is checked against, worked out once."""
    return {
        "blacklist": set(answers.get("blacklist", [])),
        "route_failed": set(answers.get("route_failed", [])),
        "kept": set(answers.get("auto_exclusions_kept", [])),
        "kept_by_you": set(answers.get("kept_countries", [])),
        "auto": dict(proposed_exclusions(ctx.countries)),
        "base": home_numbers(answers, ctx, verified or {}),
        "run_date": ctx.today.isoformat(),
        "no_study_data": {c for c in ctx.countries if answers.get("study") and study.no_data(c, ctx.study)},
    }


def always_out(code, answers, known):
    """(reason, date) of each check that also holds for a country they kept."""
    if code in known["blacklist"]:
        yield "on your blacklist", known["run_date"]
    if code in known["route_failed"]:
        where = "study-options.md" if answers.get("study") else "route-screen.md"
        yield f"failed your route check, see {where}", known["run_date"]
    if code == answers.get("current_country"):
        yield "your current country", known["run_date"]
    if code in known["no_study_data"]:
        yield study.NO_STUDY_DATA, known["run_date"]


def before_musts(code, country, answers, ctx, known):
    """(count key, reason, date) of each check that comes before the "must have" filters."""
    run_date = known["run_date"]
    if code in known["auto"] and code not in known["kept"]:
        yield (None, f"automatic exclusion: {known['auto'][code]}",
               _first_date(country, exclusion_facts(country), run_date))
    chosen = study.left_out(code, answers, ctx, household_cost(code, country, answers, ctx))
    if chosen:
        yield (*chosen, run_date)
    if entry_for(code, answers, ctx) == "no_admission":
        yield "entry_no_admission", "no admission for your passport", ctx.matrix_date or run_date
    if not residence_gate(code, country, answers, ctx.free_movement)[0]:
        ends = ends_too_soon(country, answers)
        reason = (f"the permit that could fit you ends after {ends} months, before the stay you plan" if ends else
                  "no cached residence route fits your passport, income source and funds "
                  "(unverified until the route screen)")
        yield "route_gate", reason, fact_date(country, "residence_routes") or run_date


def check_musts(code, country, answers, custom, ctx):
    """(reasons, categories that failed, flags, count keys) of the "must have" filters."""
    importance = answers.get("importance", {})
    reasons, failed, flags, counted = [], [], [], []
    for key in category_keys(answers):
        if importance.get(key) != "must":
            continue
        reason = must_fail(key, code, country, answers, ctx)
        if not reason and key == "residence" and fails_for_no_pr(code, country, answers, ctx):
            reason = NO_PR_REASON
        if reason:
            reasons.append(f"{key}: {reason}")
            failed.append(key)
            counted.append(key)
        elif must_unknown(key, code, country, answers, ctx):
            flags.append(f"unknown-must:{key}")
        if not reason and key == "religion" and restricted_majority(country, answers):
            flags.append("religious-restrictions")
    for c in answers.get("custom_categories", []):
        if c.get("importance") == "must":
            est = custom.get(c["key"], {}).get(code)
            if est is not None and est < CUSTOM_PASS:
                reasons.append(f"{c.get('label', c['key'])} below {CUSTOM_PASS} (estimate, unverified)")
                counted.append(f"custom:{c['key']}")
    return reasons, failed, flags, counted


def rank(answers, weights, ctx, verified=None, custom=None):
    verified = counted_scores(verified, answers)
    custom = custom or {}
    known = setup(answers, ctx, verified)
    run_date, kept, base = known["run_date"], known["kept"], known["base"]
    customs = answers.get("custom_categories", [])
    counts = {}
    ranked, removed, no_data, no_better = [], [], [], []

    def remove(code, country, reason, info_date, *keys):
        removed.append(Removal(code, country["name"], reason, info_date))
        for key in keys:
            counts[key] = counts.get(key, 0) + 1

    for code in sorted(ctx.countries):
        country = ctx.countries[code]
        out = next(always_out(code, answers, known), None)
        if out:
            remove(code, country, *out, *(["study_no_data"] if out[0] == study.NO_STUDY_DATA else []))
            continue
        if not country.get("facts"):
            no_data.append(code)
            continue
        no_pr = route_no_pr(code, country, answers, ctx.free_movement)
        if code in known["kept_by_you"]:
            ranked.append(_score_row(code, country, answers, weights, ctx, verified, custom, customs, base,
                                     ["kept-by-you"], no_pr))
            continue
        out = next(before_musts(code, country, answers, ctx, known), None)
        if out:
            key, reason, date = out
            remove(code, country, reason, date, *([key] if key else []))
            continue
        reasons, failed, flags, counted = check_musts(code, country, answers, custom, ctx)
        flags = list(residence_gate(code, country, answers, ctx.free_movement)[1]) + flags
        worse = None if reasons or code in kept else no_better_than_home(
            code, country, verified.get(code, {}), answers, ctx, base)
        if worse:
            no_better.append(code)
            text, named = worse
            remove(code, country, text, _first_date(country, _compared_facts(named, answers), run_date),
                   "not_better_than_home")
            continue
        if reasons:
            facts = [f for key in failed for f in reason_facts(key, country, answers, ctx)]
            if f"residence: {NO_PR_REASON}" in reasons:
                facts.insert(0, "residence_routes")
            remove(code, country, "; ".join(reasons), _first_date(country, facts, run_date), *counted)
            continue
        ranked.append(_score_row(code, country, answers, weights, ctx, verified, custom, customs, base, flags, no_pr))

    if answers.get("study"):
        ranked.sort(key=lambda r: study.order_key(
            r, score_category("cost", r.code, ctx.countries[r.code], answers, ctx), answers, ctx))
    else:
        ranked.sort(key=lambda r: (-r.total, r.name))
    within = _within_budget(ranked, answers)
    lowest = _lowest_cost(ranked) if within == [] else []
    budget_first, budget_line = (None, None) if within is None else which_list_first(ranked, answers)
    kept_out = [r for r in removed if r.code in kept - known["blacklist"] - {answers.get("current_country")}]
    home_rule = short_list_reason([r.code for r in ranked], no_better, kept | known["kept_by_you"], answers, ctx, base, verified)
    return RankResult(run_date, ranked, removed, counts, no_data, within, answers.get("budget_usd"), lowest,
                      budget_first, budget_line, kept_out, home_rule, household_words(answers))


def _fmt(score):
    return f"{score:g}"


def _short_list_lines(result):
    rule = result.home_rule
    if not rule:
        return []
    after = (f"Without {REASON_WORDS[rule['reason']]} among the reasons for moving the list has {rule['listed']}."
             if rule["reason"] else "Taking out one reason for moving does not make the list longer.")
    return [f"The rule on countries no better than home left out {rule['left_out']} and leaves "
            f"{len(result.ranked)}. {after}", ""]


def _kept_out_lines(result):
    if not result.kept_out:
        return []
    return ["Automatic exclusions you kept that another filter leaves out:", "",
            *(f"- {r.name}: {r.reason}" for r in result.kept_out), ""]


def _within_lines(result, answers):
    if result.within_budget is None:
        return []
    budget, cost = f"{result.budget_usd:,.0f} USD a month", study.cost_words(answers)
    one, many = study.cost_words(answers, article=True), "living costs" if cost == "living cost" else cost
    lines = ["## Within your budget", "", result.budget_line, ""]
    if result.within_budget:
        lines += [f"The first ranked countries with {one} for your household within {budget}.", ""]
        rows = result.within_budget
    else:
        lines += [f"No ranked country with {one} on file is within your budget of {budget}.", ""]
        rows = result.lowest_cost
        if not rows:
            return lines
        lines += [f"The lowest {many} on file among the ranked countries:", ""]
    lines += [f"| Rank | Country | Total | {cost.capitalize()} a month (USD) |", "| ---: | :--- | ---: | ---: |"]
    lines += [f"| {w['rank']} | {w['name']} | {w['total']:g} | {w['cost']:,} |" for w in rows]
    return lines + [""]


def _assumption_line(result, ctx, answers):
    live = [r.name for r in result.ranked if live_cost(r.code, answers, ctx) is not None]
    return assumes(answers) + (f" Read live instead: {', '.join(live)}." if live else "")


def _late_lines(result):
    late = [r.name for r in result.ranked if "too-late" in r.flags]
    return [f"Too late for your date, by the route screen: {', '.join(late)}. They stay in the table and are not "
            "offered for a deep dive or as the pick."] if late else []


def _ranking_md(result, ctx, answers=None):
    answers = answers or {}
    lines = ["# Ranking", ""]
    if not result.ranked:
        lines += [NO_COUNTRY, ""]
    stale = {f for r in result.ranked for f in r.flags if f.startswith("stale:")}
    old = {f for r in result.ranked for f in r.flags if f.startswith("old-data:")}
    lines += [
        f"Run date: {result.run_date}",
        f"Visa data date: {ctx.matrix_date or 'unknown'}" if ctx.matrix else NO_TABLE,
        f"Stale facts used (older than 18 months): {len(stale)} kinds, flagged per country as stale:<fact>",
        f"Old data used (data year more than 5 years back): {len(old)} kinds, flagged per country as old-data:<fact>",
        f"Ranked: {len(result.ranked)} · Removed: {len(result.removed)} · Not enough data yet: {len(result.no_data)}",
        f"Household: {result.household}",
        _assumption_line(result, ctx, answers),
        *time_lines(answers, ctx.today),
        *_late_lines(result),
        "",
        *fit_lines(fit(result.ranked, answers, ctx)),
        "## Filters that removed countries",
        "",
        "| Filter | Countries removed |",
        "| :--- | ---: |",
    ]
    for key, n in sorted(result.knockout_counts.items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append(f"| {key} | {n} |")
    lines.append("")
    if result.knockout_counts.get("route_gate"):
        lines += [ROUTE_FIRST, ""]
    lines += _short_list_lines(result) + _kept_out_lines(result)
    lines += _within_lines(result, answers)
    lines += study_report.section(study_report.report(result, answers, ctx), answers)
    if result.ranked:
        cols = list(result.ranked[0].scores)
        lines += [
            "## Ranking",
            "",
            f"| Rank | Country | Total | {study.cost_words(answers).capitalize()} a month (USD) | " + " | ".join(cols) + " | Way in | Flags |",
            "| ---: | :--- | ---: | ---: | " + " | ".join("---:" for _ in cols) + " | :--- | :--- |",
        ]
        for i, r in enumerate(result.ranked, 1):
            cells = " | ".join(_fmt(r.scores[c]) for c in cols)
            way = "; ".join(r.ways) or "none on file"
            cost = "no data" if r.cost is None else (f"{r.cost:,}{like_words(r.code, ctx.countries[r.code], answers or {}, ctx)}"
                                                       f"{study.cost_note(r.code, answers, ctx)}")
            lines.append(f"| {i} | {r.name} | {r.total:g} | {cost} | {cells} | {way} | {', '.join(r.flags)} |")
        lines.append("")
    if result.no_data:
        lines += ["## Not enough data yet", "", ", ".join(result.no_data), ""]
    return "\n".join(lines)


def _removed_block(result):
    lines = [
        START,
        f"## Removed by the ranking ({result.run_date})",
        "",
        "| Code | Country | Reason | Information date |",
        "| :--- | :--- | :--- | :--- |",
    ]
    for r in sorted(result.removed, key=lambda r: r.code):
        lines.append(f"| {r.code} | {r.name} | {r.reason} | {r.info_date} |")
    lines.append(END)
    return "\n".join(lines)


def write_outputs(result, workspace, ctx, answers=None):
    found = fit(result.ranked, answers or {}, ctx)
    stored = asdict(result) | ({"lifestyle": found} if found else {})
    degree = study_report.report(result, answers or {}, ctx)
    if degree:
        stored["study"] = degree
    write_text(workspace / "ranking.md", _ranking_md(result, ctx, answers))
    write_text(workspace / "ranking.json", json.dumps(stored, ensure_ascii=False, indent=2))
    path = workspace / "removed.md"
    block = _removed_block(result)
    if path.exists():
        text = path.read_text(encoding="utf-8")
        if START in text and END in text:
            before, rest = text.split(START, 1)
            after = rest.split(END, 1)[1]
            text = before + block + after
        else:
            text = text.rstrip("\n") + "\n\n" + block + "\n"
    else:
        text = "# Removed countries\n\n" + block + "\n"
    write_text(path, text)
