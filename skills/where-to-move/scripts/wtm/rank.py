"""Rank every country for one person and write the workspace outputs."""

from dataclasses import asdict, dataclass, field
import json

from .constants import CATEGORY_FACTS, CATEGORY_KEYS, CUSTOM_PASS
from .data import fact, fact_date, months_between, old_facts, write_text
from .home import home_flags, reference_scores
from .knockouts import (
    exclusion_facts,
    must_fail,
    must_unknown,
    proposed_exclusions,
    reason_facts,
    residence_gate,
    restricted_majority,
    route_no_pr,
    ways_in,
)
from .scoring import (
    FAMILY_FACTS,
    JUSTICE_FACTS,
    OWN_PASSPORT_TEN,
    SERVICE_FACTS,
    chosen_family,
    chosen_justice,
    counts_health_costs,
    entry_for,
    household_multiplier,
    score_category,
    score_flags,
    visit_state,
)

START = "<!-- rank.py start -->"
END = "<!-- rank.py end -->"
NO_COUNTRY = "No country passed all the filters."
ROUTE_FIRST = 'The route check comes first, so countries counted under route_gate may also fail a "must have".'
TOP = 10
WITHIN_SHOWN = 5


@dataclass
class Row:
    code: str
    name: str
    total: float
    scores: dict
    flags: list = field(default_factory=list)
    ways: list = field(default_factory=list)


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


def _within_budget(ranked, answers, ctx):
    """Only for a budget that is a wish, and only when one of the first 10 is above it."""
    budget = answers.get("budget_usd")
    if not budget or answers.get("importance", {}).get("cost") not in ("very", "nice"):
        return None
    multiplier = household_multiplier(answers.get("family"))
    costs = [fact(ctx.countries[row.code], "cost_single_usd") for row in ranked]
    costs = [None if cost is None else cost * multiplier for cost in costs]
    if not any(cost is not None and cost > budget for cost in costs[:TOP]):
        return None
    found = [{"rank": i, "code": row.code, "name": row.name, "total": row.total, "cost": round(cost)}
             for i, (row, cost) in enumerate(zip(ranked, costs), 1) if cost is not None and cost <= budget]
    return found[:WITHIN_SHOWN]


def _score_row(code, country, answers, weights, ctx, verified, custom, customs, base, flags):
    scores = {}
    for key in list(CATEGORY_KEYS) + [f"custom:{c['key']}" for c in customs]:
        if not weights.get(key):
            continue
        if code in verified and key in verified[code]:
            scores[key] = float(verified[code][key])
            continue
        if key.startswith("custom:"):
            value = custom.get(key.split(":", 1)[1], {}).get(code)
        else:
            value = score_category(key, code, country, answers, ctx)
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
        if value is None:
            scores[key] = 5.0
            flags.append(f"missing:{key}")
        else:
            scores[key] = round(float(value), 2)
    zone = fact(country, "short_stay_zone")
    if answers.get("stay") == "short_visits" and zone:
        flags.append(f"shared-90-180:{zone}")
    flags.extend(_nationality_flags(code, country, answers))
    flags.extend(_family_point_flags(code, country, answers))
    days = visit_state(code, answers, ctx)
    if days is not None:
        flags.append("unknown-visa-length" if days == "unknown" else f"short-visa:{days}")
    flags.extend(home_flags(code, country, verified.get(code, {}), answers, ctx, base))
    total = round(sum(weights[k] * s / 10 for k, s in scores.items()), 1)
    return Row(code, country["name"], total, scores, flags, ways_in(code, country, answers, ctx.free_movement))


def rank(answers, weights, ctx, verified=None, custom=None):
    verified = verified or {}
    custom = custom or {}
    run_date = ctx.today.isoformat()
    importance = answers.get("importance", {})
    must_keys = [k for k in CATEGORY_KEYS if importance.get(k) == "must"]
    customs = answers.get("custom_categories", [])
    blacklist = set(answers.get("blacklist", []))
    kept = set(answers.get("auto_exclusions_kept", []))
    kept_by_you = set(answers.get("kept_countries", []))
    auto = dict(proposed_exclusions(ctx.countries))
    base = reference_scores(answers, ctx, verified)
    counts = {}
    ranked, removed, no_data = [], [], []

    def remove(code, country, reason, info_date):
        removed.append(Removal(code, country["name"], reason, info_date))

    for code in sorted(ctx.countries):
        country = ctx.countries[code]
        if code in blacklist:
            remove(code, country, "on your blacklist", run_date)
            continue
        if code == answers.get("current_country"):
            remove(code, country, "your current country", run_date)
            continue
        if not country.get("facts"):
            no_data.append(code)
            continue
        if code in kept_by_you:
            ranked.append(_score_row(code, country, answers, weights, ctx, verified, custom, customs, base, ["kept-by-you"]))
            continue
        if code in auto and code not in kept:
            date = _first_date(country, exclusion_facts(country), run_date)
            remove(code, country, f"automatic exclusion: {auto[code]}", date)
            continue
        if entry_for(code, answers, ctx) == "no_admission":
            counts["entry_no_admission"] = counts.get("entry_no_admission", 0) + 1
            remove(code, country, "no admission for your passport", ctx.matrix_date or run_date)
            continue
        flags = []
        passes, gate_flags = residence_gate(code, country, answers, ctx.free_movement)
        if not passes:
            counts["route_gate"] = counts.get("route_gate", 0) + 1
            remove(
                code,
                country,
                "no cached residence route fits your income source and funds (unverified until the route screen)",
                fact_date(country, "residence_routes") or run_date,
            )
            continue
        flags.extend(gate_flags)
        if weights.get("residence") and route_no_pr(code, country, answers, ctx.free_movement):
            flags.append("route-no-pr")

        reasons, failed = [], []
        for key in must_keys:
            reason = must_fail(key, code, country, answers, ctx)
            if reason:
                reasons.append(f"{key}: {reason}")
                failed.append(key)
                counts[key] = counts.get(key, 0) + 1
            elif must_unknown(key, code, country, answers, ctx):
                flags.append(f"unknown-must:{key}")
            if not reason and key == "religion" and restricted_majority(country, answers):
                flags.append("religious-restrictions")
        for c in customs:
            if c.get("importance") == "must":
                est = custom.get(c["key"], {}).get(code)
                if est is not None and est < CUSTOM_PASS:
                    ckey = f"custom:{c['key']}"
                    reasons.append(f"{c.get('label', c['key'])} below {CUSTOM_PASS} (estimate, unverified)")
                    counts[ckey] = counts.get(ckey, 0) + 1
        if reasons:
            facts = [f for key in failed for f in reason_facts(key, country, answers, ctx)]
            remove(code, country, "; ".join(reasons), _first_date(country, facts, run_date))
            continue
        ranked.append(_score_row(code, country, answers, weights, ctx, verified, custom, customs, base, flags))

    ranked.sort(key=lambda r: (-r.total, r.name))
    within = _within_budget(ranked, answers, ctx)
    return RankResult(run_date, ranked, removed, counts, no_data, within, answers.get("budget_usd"))


def _fmt(score):
    return f"{score:g}"


def _within_lines(result):
    if result.within_budget is None:
        return []
    budget = f"{result.budget_usd:,.0f} USD a month"
    lines = ["## Within your budget", ""]
    if not result.within_budget:
        return lines + [f"No ranked country with a living cost on file is within your budget of {budget}.", ""]
    lines += [f"The first ranked countries with a living cost for your household within {budget}.", "",
              "| Rank | Country | Total | Living cost a month (USD) |", "| ---: | :--- | ---: | ---: |"]
    lines += [f"| {w['rank']} | {w['name']} | {w['total']:g} | {w['cost']:,} |" for w in result.within_budget]
    return lines + [""]


def _ranking_md(result, ctx):
    lines = ["# Ranking", ""]
    if not result.ranked:
        lines += [NO_COUNTRY, ""]
    stale = {f for r in result.ranked for f in r.flags if f.startswith("stale:")}
    old = {f for r in result.ranked for f in r.flags if f.startswith("old-data:")}
    lines += [
        f"Run date: {result.run_date}",
        f"Visa data date: {ctx.matrix_date or 'unknown'}",
        f"Stale facts used (older than 18 months): {len(stale)} kinds, flagged per country as stale:<fact>",
        f"Old data used (data year more than 5 years back): {len(old)} kinds, flagged per country as old-data:<fact>",
        f"Ranked: {len(result.ranked)} · Removed: {len(result.removed)} · Not enough data yet: {len(result.no_data)}",
        "",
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
    lines += _within_lines(result)
    if result.ranked:
        cols = list(result.ranked[0].scores)
        lines += [
            "## Ranking",
            "",
            "| Rank | Country | Total | " + " | ".join(cols) + " | Way in | Flags |",
            "| ---: | :--- | ---: | " + " | ".join("---:" for _ in cols) + " | :--- | :--- |",
        ]
        for i, r in enumerate(result.ranked, 1):
            cells = " | ".join(_fmt(r.scores[c]) for c in cols)
            way = ", ".join(r.ways) or "none on file"
            lines.append(f"| {i} | {r.name} | {r.total:g} | {cells} | {way} | {', '.join(r.flags)} |")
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


def write_outputs(result, workspace, ctx):
    write_text(workspace / "ranking.md", _ranking_md(result, ctx))
    write_text(workspace / "ranking.json", json.dumps(asdict(result), ensure_ascii=False, indent=2))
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
