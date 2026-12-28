"""What moves in the ranking when some answers change. Reads the answers, saves nothing."""

import copy
import json

from .constants import CATEGORY_KEYS, STUDY_KEYS
from .persona import build_answers
from .rank import rank
from .scoring import live_cost
from .study import cost_words, prepare, settle
from .validate import BAND_MAXES, CODE_LISTS, ENUMS, LIFESTYLE, NUMBERS, PREF_ENUMS, PREF_LISTS, validate_answers
from .weights import propose_weights

TOP = 5
NAMED = 10
PREFERENCES = {*PREF_ENUMS, *PREF_LISTS, "citizenship_within", "max_flight_hours", "keep_nationality", "health_costs",
               "language", "language.mode", "language.target"}
TOP_LEVEL = {*CODE_LISTS, *ENUMS, *NUMBERS, *BAND_MAXES, "current_country", "reference_country", "languages",
             "why_move", "custom_categories", "invest", "religion", "rent_now_usd", "visit_days", "adults", "children",
             "move_by", "date_fixed", "date_reason"}
# The answers a residence route is checked with. When one changes, a failed check no longer holds.
ROUTE_KEYS = {"nationalities", "spouse_nationalities", "income_source", "monthly_income_usd", "income_band_max",
              "savings_usd", "savings_band_max", "family", "adults", "children", "age_band", "stay", "invest",
              "need_local_job"}
# The search for a degree also rests on these.
STUDY_ROUTE_KEYS = {"study", "languages", "budget_usd", "current_country"}
# With these a country can also come too late. Where they live decides which consulate takes the papers.
TIME_KEYS = ROUTE_KEYS | {"move_by", "date_fixed", "current_country"}
BANDS = {"monthly_income_usd": "income_band_max", "savings_usd": "savings_band_max"}


def _known_path(path):
    group, _dot, key = path.partition(".")
    if group == "importance":
        return key in (*CATEGORY_KEYS, "study")
    if group == "preferences":
        return key in PREFERENCES
    if group == "lifestyle":
        return key in (*LIFESTYLE, "flex", "flex_on")
    if group == "study":
        return key in STUDY_KEYS
    return path in TOP_LEVEL


def parse_changes(items):
    """[(path, value)] from "budget_usd=1500" or "importance.cost=must". ValueError names a mistake."""
    changes = []
    for item in items:
        path, equals, raw = item.partition("=")
        path = path.strip()
        if not equals or not _known_path(path):
            raise ValueError(f"{item!r}: write an answer of answers.json and its new value, such as budget_usd=1500, "
                             "importance.cost=must or preferences.taxes=low")
        try:
            value = json.loads(raw)
        except ValueError:
            value = raw.strip()
        changes.append((path, value))
    return changes


def _get(answers, path):
    value = answers
    for key in path.split("."):
        value = value.get(key) if isinstance(value, dict) else None
    return value


def _set(answers, path, value):
    *groups, last = path.split(".")
    for group in groups:
        if not isinstance(answers.get(group), dict):
            answers[group] = {}
        answers = answers[group]
    answers[last] = value


def _check(answers, countries):
    problems = validate_answers(answers, countries)
    if problems:
        raise ValueError("; ".join(problems))


def _lead_with_full_funding(new, paths):
    """A full scholarship leaves no budget to start from, so the scholarship leads, unless they named another lead."""
    study = new.get("study") or {}
    if study.get("funding") != "full" or study.get("lead") != "budget" or "study.lead" in paths:
        return []
    study["lead"] = "scholarship"
    if study.get("then") == "scholarship":
        del study["then"]
    return ["study.lead: budget to scholarship, because a full scholarship leaves no budget to start from"]


def changed_answers(answers, changes, personas, countries=None):
    """(a changed copy, one line for each other answer that moved with it)."""
    new = copy.deepcopy(answers)
    assumed = new.get("assumed") or {}
    paths = {path for path, _value in changes}
    settled = []
    for path, value in changes:
        _set(new, path, value)
        assumed.pop(".".join(path.split(".")[:2]), None)
        if path in BANDS and BANDS[path] not in paths:
            new[BANDS[path]] = None
    if "family" in paths and "children" in assumed:
        del assumed["children"], new["children"]  # the profile assumes it again when it applies
    lead = _lead_with_full_funding(new, paths)
    new, counted = settle(new), new
    if new is not counted and answers.get("budget_usd") is not None:
        paths.add("budget_usd")
        settled = ["budget_usd and the cost are not counted: a full scholarship pays for living there"]
    settled += lead
    if new.get("persona") in personas:
        _check(new, countries)
        new = build_answers(new["persona"], new, personas)[0]
    notes = settled
    searched = STUDY_ROUTE_KEYS if new.get("study") else set()
    for path in ("budget_usd", "children"):
        if path not in paths and _get(new, path) != _get(answers, path):
            notes.append(f"{path}: {_text(_get(answers, path))} to {_text(_get(new, path))}, "
                         "because the profile takes it from your other answers")
    if new.get("route_failed") and any(new.get(key) != answers.get(key) for key in ROUTE_KEYS | searched):
        notes.append(f"{len(new['route_failed'])} that failed your route check count again, they need a new check")
        new["route_failed"] = []
    late = len(new.get("too_late") or [])
    if late and any(new.get(key) != answers.get(key) for key in TIME_KEYS | searched):
        notes.append(f"{late} that came too late for your date " + (
            "counts again, it needs a new check" if late == 1 else "count again, they need a new check"))
        new["too_late"] = []
    return new, notes


def _text(value):
    if value is None:
        return "not set"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"{value:,}"
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def _new_weights(answers, new, weights):
    """(weights for the changed answers, a line when points moved). Own points stay while the proposal does."""
    before, after = propose_weights(answers)[0], propose_weights(new)[0]
    if before == after:
        return weights, None
    moved = ", ".join(f"{k} {before.get(k, 0)} to {after[k]}" for k in after if after[k] != before.get(k, 0))
    own = "" if weights == before else " The points you changed yourself are not in it."
    return after, f"The points are split again: {moved}.{own}"


def _within(result, answers):
    budget = answers.get("budget_usd")
    return sum(1 for r in result.ranked if r.cost is not None and r.cost <= budget) if budget else None


def _flag_line(row, before):
    parts = [f"{word} {', '.join(flags)}" for word, flags in (
        ("now", [f for f in row.flags if f not in before]), ("no longer", [f for f in before if f not in row.flags]))
        if flags]
    return f"{row.name}: {'; '.join(parts)}"


def _top_table(old, new):
    lines = ["| Place | Now | With the change |", "| ---: | :--- | :--- |"]
    for i in range(min(TOP, max(len(old), len(new)))):
        cells = [f"{rows[i].name} {rows[i].total:g}" if i < len(rows) else "" for rows in (old, new)]
        lines.append(f"| {i + 1} | {cells[0]} | {cells[1]} |")
    return lines + [""]


def _named(title, items):
    if not items:
        return []
    more = [f"- and {len(items) - NAMED} more"] if len(items) > NAMED else []
    return [f"## {title}: {len(items)}", "", *(f"- {item}" for item in items[:NAMED]), *more, ""]


def what_if_md(answers, weights, changes, ctx, personas, verified=None, custom=None):
    """ValueError when the changed answers are not usable."""
    new, notes = changed_answers(answers, changes, personas, ctx.countries)
    _check(new, ctx.countries)
    if verified and any(not path.startswith("importance.") for path, _value in changes):
        notes.append("Scores from your deep dives are used as they were, given for your old answers")
    lost = [code for code in ctx.live_costs
            if live_cost(code, answers, ctx) is not None and live_cost(code, new, ctx) is None]
    if lost:
        notes.append(f"The live cost of {', '.join(lost)} was read for your old answers, so the change is counted "
                     "with the model")
    new_weights, points = _new_weights(answers, new, weights)
    then, now = (rank(a, w, prepare(ctx, a), verified, custom) for a, w in ((answers, weights), (new, new_weights)))
    lines = ["# What if", ""]
    lines += [f"- {path}: {_text(_get(answers, path))} to {_text(value)}" for path, value in changes]
    lines += [f"- {note}" for note in notes] + ([f"- {points}"] if points else [])
    lines += ["", "Nothing is saved. Your answers and your ranking stay as they are.", ""]
    old_rows, new_rows = ({r.code: r for r in result.ranked} for result in (then, now))
    place = {r.code: i for i, r in enumerate(now.ranked, 1)}
    old_place = {r.code: i for i, r in enumerate(then.ranked, 1)}
    within = [_within(then, answers), _within(now, new)]
    if [(r.code, r.total, r.ways, r.cost, r.flags) for r in then.ranked] == [
            (r.code, r.total, r.ways, r.cost, r.flags) for r in now.ranked] and within[0] == within[1]:
        return "\n".join([*lines, f"The ranking stays the same: {len(then.ranked)} countries, same order, same totals.",
                          ""])
    lines += ["| | Now | With the change |", "| :--- | ---: | ---: |",
              f"| Countries in the ranking | {len(then.ranked)} | {len(now.ranked)} |"]
    if None not in within:
        lines.append(f"| Of those, {cost_words(new)} within the budget | {within[0]} | {within[1]} |")
    lines += ["", *_top_table(then.ranked, now.ranked)]
    out = {r.code: r.reason for r in now.removed}
    lines += _named("Comes in", [f"{r.name}, number {place[r.code]}, through {'; '.join(r.ways) or 'no route on file'}"
                                 for r in now.ranked if r.code not in old_rows])
    lines += _named("Goes out", [f"{r.name}, was number {old_place[r.code]}: {out.get(r.code, 'not enough data')}"
                                 for r in then.ranked if r.code not in new_rows])
    lines += _named("Another way in", [f"{r.name}: {'; '.join(old_rows[r.code].ways)} becomes {'; '.join(r.ways)}"
                                       for r in now.ranked if r.code in old_rows and r.ways != old_rows[r.code].ways])
    lines += _named("Notes that change", [_flag_line(r, old_rows[r.code].flags) for r in now.ranked
                                          if r.code in old_rows and set(r.flags) != set(old_rows[r.code].flags)])
    return "\n".join(lines)
