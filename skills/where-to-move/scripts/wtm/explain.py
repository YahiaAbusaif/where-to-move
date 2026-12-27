"""Why a country stands where it stands, or everything that keeps it out."""

from .data import fact, fact_date, has_fact
from .fit import savings_line, three
from .home import no_better_than_home
from .knockouts import residence_gate, route_misses
from .rank import always_out, before_musts, check_musts, facts_used, rank, setup
from .scoring import counted_scores, live_cost
from .study import NO_STUDY_DATA, cost_note, cost_words, order_words
from .study_report import cost_parts, figures
from .taxes import tax_text


def _reasons_out(code, country, answers, ctx, known, verified, custom):
    """Every reason, where the ranking stops at the first."""
    reasons = [out[0] for out in always_out(code, answers, known)]
    reasons += [out[1] for out in before_musts(code, country, answers, ctx, known)]
    reasons += check_musts(code, country, answers, custom, ctx)[0]
    if code not in known["kept"]:
        worse = no_better_than_home(code, country, verified.get(code, {}), answers, ctx, known["base"])
        reasons += [worse[0]] if worse else []
    return reasons


def _route_lines(code, country, answers, ctx):
    """Each route on file and why it does not fit, when that is what keeps the country out."""
    if residence_gate(code, country, answers, ctx.free_movement)[0]:
        return []
    misses = dict.fromkeys(route_misses(route, answers) for route in fact(country, "residence_routes") or [])
    if not misses:
        return ["No residence route is on file for this country.", ""]
    return ["The routes on file and why each does not fit:", "", *(f"- {m}" for m in misses if m), ""]


def _cost_figure(row, answers, ctx):
    """What the score rests on when it is not the stored number: their way of living, or a cost read live."""
    live = live_cost(row.code, answers, ctx) is not None
    if row.cost is None or not (live or answers.get("lifestyle")):
        return ""
    return f"{row.cost:,} a month for your household ({'read live' if live else 'model, your way of living'}), "


def _figures(key, country, answers):
    """The stored single values behind a category, with the month they were read and their tier."""
    if key.startswith("custom:"):
        return "your estimate"
    if key == "taxes":
        return tax_text(country, answers) or "no data"
    shown = []
    for name in facts_used(key, answers):
        value = fact(country, name)
        if not has_fact(country, name) or isinstance(value, (list, dict)) or value is None:
            continue
        text = {True: "yes", False: "no"}[value] if isinstance(value, bool) else (
            f"{value:,}" if isinstance(value, (int, float)) else str(value))
        shown.append(f"{name} {text} ({fact_date(country, name)}, {country['facts'][name]['tier']})")
    return ", ".join(shown) or "see comparison.md"


def _points_table(row, first, country, answers, weights, verified, ctx):
    """Largest loss first. `first` is the leading row, None when this is the leading row."""
    head = ["Category", "Your points", "Score of 10", "Gets", "Loses"] + ([first.name] if first else [])
    lines = ["| " + " | ".join([*head, "Stored figures"]) + " |",
             "| :--- |" + " ---: |" * (len(head) - 1) + " :--- |"]
    lost = {k: weights[k] * (10 - s) / 10 for k, s in row.scores.items()}
    for key in sorted(lost, key=lambda k: -lost[k]):
        shown = "from your deep dive" if key in verified else (
            figures(row.code, answers, ctx) if key == "study" else _figures(key, country, answers))
        if key == "cost" and key not in verified:
            shown = cost_parts(row, answers, ctx) + _cost_figure(row, answers, ctx) + shown
        cells = [key, f"{weights[key]:g}", f"{row.scores[key]:g}", f"{weights[key] - lost[key]:.1f}", f"{lost[key]:.1f}"]
        if first:
            cells.append(f"{weights[key] * first.scores[key] / 10:.1f}")
        lines.append("| " + " | ".join([*cells, shown]) + " |")
    return lines + [""]


def _place(code, ranked):
    return next((i for i, row in enumerate(ranked, 1) if row.code == code), None)


def _row_lines(place, ranked, country, answers, weights, verified, ctx):
    row = ranked[place - 1]
    first = None if place == 1 else ranked[0]
    lines = []
    if first and first.total < row.total:
        lines += [f"{first.name} is number 1 with {first.total:g} points, because the total does not come first in "
                  "the order.", ""]
    elif first:
        lines += [f"{first.total - row.total:.1f} points behind {first.name}, number 1.", ""]
    lines += [f"Way in: {'; '.join(row.ways) or 'none on file'}", ""]
    if row.cost is not None:
        budget = answers.get("budget_usd")
        lines += [f"{cost_words(answers).capitalize()} for the household: {row.cost:,} USD a month"
                  + cost_note(row.code, answers, ctx)
                  + (f", your budget is {budget:,.0f}." if budget else "."), ""]
    amounts = three(country, answers)
    if amounts:
        way = "your way" if answers.get("lifestyle") else "an ordinary way"
        lines += [f"Living there a month: saver {amounts[0]:,}, {way} {amounts[1]:,}, comfortable {amounts[2]:,} "
                  "(model).", ""]
    steps = savings_line(row.code, country, answers, ctx)
    if steps:
        lines += [steps, ""]
    if row.flags:
        lines += [f"Flags: {', '.join(row.flags)}", ""]
    return lines + _points_table(row, first, country, answers, weights, verified, ctx)


def _explain_one(code, answers, weights, ctx, known, ranked, verified, custom):
    country = ctx.countries[code]
    lines = [f"# {country['name']} ({code})", ""]
    if not country.get("facts"):
        return lines + ["Not ranked: not enough data on file.", ""]
    reasons = _reasons_out(code, country, answers, ctx, known, verified, custom)
    routes = _route_lines(code, country, answers, ctx)
    place = _place(code, ranked)
    if place:
        order = f"ordered by {order_words(answers)}, " if answers.get("study") else ""
        lines += [f"Number {place} of {len(ranked)}, {order}{ranked[place - 1].total:g} points.", ""]
        if reasons:
            lines += ["You kept it. Without that it would be out:", "", *(f"- {r}" for r in reasons), "", *routes]
        return lines + _row_lines(place, ranked, country, answers, weights, verified.get(code, {}), ctx)
    lines += ["Not in the ranking. Every reason:", "", *(f"- {r}" for r in reasons), "", *routes]
    if NO_STUDY_DATA in reasons:
        lines += ["Its fees, languages of teaching and rules for students can be looked up and saved in "
                  "study-facts.json. Then it is ranked.", ""]
    if code == answers.get("current_country") or NO_STUDY_DATA in reasons:
        return lines
    kept = dict(answers, kept_countries=[*answers.get("kept_countries", []), code],
                **{key: [c for c in answers.get(key, []) if c != code] for key in ("blacklist", "route_failed")})
    others = rank(kept, weights, ctx, verified, custom).ranked
    place = _place(code, others)
    first = [words for key, words in (("blacklist", "your blacklist"), ("route_failed", "the failed route checks"))
             if code in answers.get(key, [])]
    condition = f"take it off {' and '.join(first)} and keep it" if first else "keep it anyway"
    lines += [f"If you {condition}, it would be number {place} of {len(others)} with "
              f"{others[place - 1].total:g} points.", ""]
    return lines + _row_lines(place, others, country, answers, weights, verified.get(code, {}), ctx)


def explain_md(codes, answers, weights, ctx, verified=None, custom=None):
    verified, custom = counted_scores(verified, answers), custom or {}
    known = setup(answers, ctx, verified)
    ranked = rank(answers, weights, ctx, verified, custom).ranked
    return "\n".join(line for code in codes
                     for line in _explain_one(code, answers, weights, ctx, known, ranked, verified, custom))
