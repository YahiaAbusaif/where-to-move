"""How many countries meet the person's "must have" conditions, alone and together.

Each condition is an integer bitmask over the countries that have facts."""

from itertools import combinations

from .compare import reference_code
from .constants import CUSTOM_PASS, FAITHS, LOWEST_THIRD, SERVICE_PASS, TAX_LIMITS, category_keys
from .data import fact
from .home import FIXED_LIMIT, LIMITS, reference
from .knockouts import (
    JUSTICE_LABELS,
    MAJORITY_ASKED,
    fails_for_no_pr,
    justice_musts,
    must_fail,
    part_fail,
    part_unknown,
    route_no_pr,
)
from .rank import NO_PR_REASON, category_points, rank
from .scoring import JUSTICE_FACTS, counted_scores, household_cost, score_category
from .study import ABOVE_BUDGET, NO_SCHEME, NO_STUDY_DATA, NOT_TAUGHT, cost_words
from .weights import propose_weights

NEAREST = 5
# A ranking shorter than this says what is missing from it and what would fill it.
SHORT_LIST = 5
NAMED = 5
# How many countries each row of "What would fill the list" names.
FILL_NAMED = 3
# The removals that come before the conditions: how the ranking's reason starts, and how they are counted.
BEFORE_CONDITIONS = (
    ("automatic exclusion", "automatic exclusions"),
    ("no cached residence route", "with no residence route that fits"),
    ("the permit that could fit you ends", "where the permit that could fit ends too soon for the stay you plan"),
    ("failed your route check", "that failed your route check"),
    ("no admission", "with no admission for your passport"),
    ("on your blacklist", "on your blacklist"),
    ("your current country", "your current country"),
    (NO_STUDY_DATA, "without study data"),
    (NOT_TAUGHT, "with no degree in a language you can study in"),
    (NO_SCHEME, "with no scholarship on file that is open to you"),
    (ABOVE_BUDGET, "with living and fees above what you can spend"),
)
VERY_SCORE = 7
ENTRY_LABELS = {
    "visa_free": "entry without a visa",
    "on_arrival": "entry without a visa, with one on arrival or with an e-visa",
    "easy_visa": "your passport is admitted",
}


def _prefs(answers):
    return answers.get("preferences", {})


def _homicide_label(answers, ctx):
    mode = _prefs(answers).get("safety_limit", "fixed")
    home = reference(answers, ctx)
    base = None if home is None else fact(home, "homicide_rate")
    if mode == "fixed" or base is None:
        return f"homicide rate under {FIXED_LIMIT} per 100,000"
    if mode == "safer":
        return f"homicide rate under {base:g} per 100,000, the rate of {home.get('name', reference_code(answers))}"
    return f"homicide rate of {round(LIMITS[mode](base), 2):g} per 100,000 or less"


def _justice_label(part):
    above = [f"{JUSTICE_LABELS[key]} above {LOWEST_THIRD[key]:g}" for key in JUSTICE_FACTS[part]]
    return " or ".join(above)


def _language_label(answers, ctx):
    pref = _prefs(answers).get("language") or {"mode": "speak"}
    mode = pref.get("mode", "speak")
    if mode == "learn_any":
        return None
    if mode == "target":
        target = pref.get("target") or ""
        name = ctx.languages.get(target, {}).get("name", target.replace("branch:", "a language of the branch "))
        return f"{name} is spoken there"
    if mode == "close":
        return "a language there is close to one you speak"
    return "one of your languages is widely spoken"


def _religion_parts(answers):
    env = _prefs(answers).get("religion_env", "practise_freely")
    faith = answers.get("religion")
    parts = []
    if env in MAJORITY_ASKED:
        parts.append(("majority", "majority", f"a {MAJORITY_ASKED[env][1]} majority"))
    # With a majority asked for, restrictions only remove a country for a person of that faith.
    if env == "practise_freely" or env == f"{faith}_majority":
        parts.append(("worship_restrictions", "restrictions", "no high restrictions on your religious practice"))
    if env == "practise_freely" and faith in FAITHS:
        parts.append(("worship", "worship", "a place of worship for your faith"))
    return parts


def _parts(category, answers, ctx):
    """(key, part, label) of every condition the person asked for in one "must have" category."""
    prefs = _prefs(answers)

    def one(label):
        return [(category, None, label)] if label else []

    if category == "entry":
        out = [("entry", "level", ENTRY_LABELS[prefs.get("entry_max", "easy_visa")])]
        if answers.get("stay") == "short_visits" and answers.get("visit_days"):
            out.append(("entry_days", "days", f"allowed days cover your visits of {answers['visit_days']} days"))
        return out
    if category == "residence":
        return one("a path to permanent residence")
    if category == "citizenship":
        out = [("citizenship", "path", "a path to citizenship")]
        if prefs.get("citizenship_within") is not None:
            label = f"citizenship within {prefs['citizenship_within']} years"
            out.append(("citizenship_within", "within", label))
        if prefs.get("keep_nationality"):
            out.append(("keep_nationality", "keep", "you can keep your nationality"))
        return out
    if category == "cost":
        budget = answers.get("budget_usd")
        return one(budget and f"{cost_words(answers)} of your household within {budget:,.0f} USD a month")
    if category == "taxes":
        limit = TAX_LIMITS.get(prefs.get("taxes", "balanced"))
        return one(limit and f"taxes of {limit} USD or less out of every 100")
    if category == "economy":
        return one("no currency collapse or very high inflation")
    if category == "jobs":
        return one("local job market open to foreigners")
    if category == "rule_of_law":
        return [(part, part, _justice_label(part)) for part in justice_musts(answers)]
    if category == "safety":
        return [("homicide", "homicide", _homicide_label(answers, ctx)), ("war", "war", "no active war")]
    if category == "culture":
        return one(prefs.get("cultures") and "a culture you chose")
    if category == "religion":
        return _religion_parts(answers)
    if category == "language":
        return one(_language_label(answers, ctx))
    if category == "services":
        return [(f"services:{s}", s, f"{s} score of {SERVICE_PASS} or more out of 10")
                for s in prefs.get("services") or []]
    if category == "climate":
        return one(prefs.get("climate") and "a climate you chose")
    if category == "distance":
        hours = prefs.get("max_flight_hours")
        return one(hours is not None and f"at most {hours:g} hours by air")
    if category == "ownership":
        labels = {"property": "foreigners can buy property", "business": "a business needs no local partner"}
        return [(part, part, label) for part, label in labels.items() if part in (prefs.get("ownership") or [])]
    if category == "study":
        return one("degrees in a language you can study in are taught widely")
    raise KeyError(category)


def _conditions(answers, ctx, custom):
    """(key, label, check) in category order; check(code, country) gives (met, unknown)."""
    importance = answers.get("importance", {})

    def category_check(category, part):
        def check(code, country):
            if part_fail(category, part, code, country, answers, ctx):
                return False, False
            return True, part_unknown(category, part, code, country, answers, ctx)

        return check

    def custom_check(estimates):
        def check(code, country):
            estimate = estimates.get(code)
            return estimate is None or estimate >= CUSTOM_PASS, estimate is None

        return check

    out = [(key, label, category_check(category, part))
           for category in category_keys(answers) if importance.get(category) == "must"
           for key, part, label in _parts(category, answers, ctx)]
    for c in answers.get("custom_categories", []):
        if c.get("importance") == "must":
            label = f"{c.get('label', c['key'])}, estimate of {CUSTOM_PASS} or more"
            out.append((f"custom:{c['key']}", label, custom_check(custom.get(c["key"], {}))))
    return out


def _meeting(masks, keys, everyone):
    out = everyone
    for key in keys:
        out &= masks[key]
    return out


def _count(mask):
    return bin(mask).count("1")


def _members(mask, codes):
    return [code for i, code in enumerate(codes) if mask >> i & 1]


def _together(masks, everyone):
    """Add one condition at a time, the one that leaves the fewest; ties go to category order."""
    left, out, remaining = everyone, [], list(masks)
    while remaining:
        key = min(remaining, key=lambda k: _count(left & masks[k]))
        remaining.remove(key)
        left &= masks[key]
        out.append({"key": key, "left": _count(left)})
    return out


def _conflict(masks, everyone):
    """The smallest set of conditions no country meets, the first in category order. Empty when there is none."""
    for size in range(1, len(masks) + 1):
        for keys in combinations(masks, size):
            if not _meeting(masks, keys, everyone):
                return list(keys)
    return []


def _without_musts(answers):
    """The same answers with no "must have", so the ranking lists every country it could list."""
    importance = {k: "nice" if v == "must" else v for k, v in answers.get("importance", {}).items()}
    customs = [dict(c, importance="nice") for c in answers.get("custom_categories", [])]
    return dict(answers, importance=importance, custom_categories=customs)


def _above_budget(code, answers, ctx):
    return round(household_cost(code, ctx.countries[code], answers, ctx) - answers["budget_usd"])


def _nearest(masks, codes, listable, answers, ctx):
    """Of the countries the ranking could list, those that miss the fewest conditions, with the ones they miss:
    (how many, the first few). Where the budget is missed, the least money above it comes first."""
    missed = {code: [k for k in masks if not masks[k] >> i & 1] for i, code in enumerate(codes) if code in listable}
    fewest = min((len(keys) for keys in missed.values()), default=0)
    found = [{"code": c, "name": ctx.countries[c]["name"], "keys": k,
              "above": _above_budget(c, answers, ctx) if "cost" in k else None}
             for c, k in missed.items() if len(k) == fewest]
    found.sort(key=lambda n: (n["above"] or 0, n["name"], n["code"]))
    return len(found), found[:NEAREST]


def _very(survivors, answers, ctx, verified, custom):
    """How many survivors score 7 or more on every "very important" category, None when there is none."""
    importance = answers.get("importance", {})
    keys = [k for k in category_keys(answers) if importance.get(k) == "very"]
    mine = [c["key"] for c in answers.get("custom_categories", []) if c.get("importance") == "very"]
    if not keys and not mine:
        return None

    def score(key, code):
        if key in verified.get(code, {}):
            return verified[code][key]
        country = ctx.countries[code]
        if answers.get("study"):
            no_pr = route_no_pr(code, country, answers, ctx.free_movement)
            return category_points(key, code, country, answers, ctx, no_pr)
        return score_category(key, code, country, answers, ctx)

    def high(code):
        values = [score(k, code) for k in keys]
        values += [verified.get(code, {}).get(f"custom:{k}", custom.get(k, {}).get(code)) for k in mine]
        return all(v is not None and v >= VERY_SCORE for v in values)

    return {"count": sum(1 for code in survivors if high(code)), "of": len(survivors)}


def _has_must(answers):
    levels = list(answers.get("importance", {}).values())
    return "must" in levels + [c.get("importance") for c in answers.get("custom_categories", [])]


def _before_conditions(result):
    counts = [(sum(1 for r in result.removed if r.reason.startswith(start)), words)
              for start, words in BEFORE_CONDITIONS]
    return [f"{n} {words}" for n, words in counts if n]


def _listable(answers, ctx, verified):
    """For when no country meets every condition: the codes the ranking could list without the conditions, and
    how many are out for the two reasons it adds itself."""
    free = rank(_without_musts(answers), {}, ctx, verified)
    codes, no_pr = {row.code for row in free.ranked}, set()
    if answers.get("importance", {}).get("residence") == "must":
        no_pr = {c for c in codes if c not in answers.get("kept_countries", [])
                 and fails_for_no_pr(c, ctx.countries[c], answers, ctx)}
    return codes - no_pr, _gap(free.removed, len(no_pr), answers, ctx)


def _gap(removed, no_pr, answers, ctx):
    """In words, how many countries are out for the reasons the ranking adds itself."""
    worse = sum(1 for r in removed if r.reason.startswith("no better than "))
    found = []
    if worse:
        name = reference(answers, ctx)["name"]
        found.append(f"{worse} no better than {name} on most of what you are leaving for")
    if no_pr:
        found.append(f"{no_pr} whose way in leads to no permanent residence")
    return found


def _left_out(survivors, result, answers, ctx):
    """The countries that meet every condition and are not ranked, with the ranking's reason."""
    reasons = {r.code: r.reason for r in result.removed}
    found = [{"name": ctx.countries[c]["name"], "reason": reasons[c]} for c in survivors if c in reasons]
    current = answers.get("current_country")
    home = ctx.countries.get(current, {}).get("name")
    return sorted(found, key=lambda r: (r["name"] == home, r["name"]))


def _fill(answers, ctx, verified, custom):
    """For each "must have" category, the countries the ranking lists when only that one is "very important",
    the highest total first, with the proposed points."""
    def listed(**changed):
        softer = dict(answers, **changed)
        weights, _lines = propose_weights(softer)
        return [row.name for row in rank(softer, weights, ctx, verified, custom).ranked]

    importance = answers.get("importance", {})
    out = {key: listed(importance=dict(importance, **{key: "very"}))
           for key in category_keys(answers) if importance.get(key) == "must"}
    customs = answers.get("custom_categories", [])
    for chosen in customs:
        if chosen.get("importance") == "must":
            softer = [dict(c, importance="very") if c is chosen else c for c in customs]
            out[f"custom:{chosen['key']}"] = listed(custom_categories=softer)
    return out


def _within_budget(codes, answers, ctx):
    """How many countries are within a budget that is a wish and not a "must have", None when there is none."""
    budget = answers.get("budget_usd")
    if not budget or answers.get("importance", {}).get("cost") not in ("very", "nice"):
        return None
    within = [c for c in codes if not must_fail("cost", c, ctx.countries[c], answers, ctx)]
    unknown = sum(1 for c in within if household_cost(c, ctx.countries[c], answers, ctx) is None)
    return {"usd": budget, "count": len(within), "unknown": unknown,
            **({"what": cost_words(answers)} if answers.get("study") else {})}


def rarity(answers, ctx, verified=None, custom=None):
    verified, custom = counted_scores(verified, answers), custom or {}
    codes = [code for code in sorted(ctx.countries) if ctx.countries[code].get("facts")]
    everyone = (1 << len(codes)) - 1
    masks, alone, labels, gaps = {}, [], {}, 0
    for key, label, check in _conditions(answers, ctx, custom):
        results = [check(code, ctx.countries[code]) for code in codes]
        masks[key] = sum(1 << i for i, (met, _unknown) in enumerate(results) if met)
        labels[key] = label
        gaps |= sum(1 << i for i, (met, missing) in enumerate(results) if met and missing)
        unknown = sum(1 for met, missing in results if met and missing)
        alone.append({"key": key, "label": label, "count": _count(masks[key]), "unknown": unknown})
    survivors = _members(_meeting(masks, masks, everyone), codes)
    conflict = [] if survivors else _conflict(masks, everyone)
    restored = {key: _count(_meeting(masks, [k for k in masks if k != key], everyone)) for key in conflict}
    # The ranking's own removals. Weights only change the order and the flags, so none are needed.
    ranking = rank(answers, {}, ctx, verified, custom)
    listed = [row.code for row in ranking.ranked]
    short = _has_must(answers) and len(listed) < SHORT_LIST
    kept = set(answers.get("kept_countries", []))
    if conflict:
        listable, gap = _listable(answers, ctx, verified)
    else:
        out = [r for r in ranking.removed if r.code in set(survivors)]
        no_pr = sum(1 for r in out if r.reason == f"residence: {NO_PR_REASON}")
        listable, gap = set(), _gap(out, no_pr, answers, ctx)
    nearest_total, nearest = _nearest(masks, codes, listable, answers, ctx)
    return {
        "total": len(codes),
        "alone": alone,
        "together": _together(masks, everyone),
        "conflict": conflict,
        "met_unknown": _count(_meeting(masks, masks, everyone) & gaps),
        "restored": restored,
        "before": _before_conditions(ranking),
        "gap": gap,
        "nearest": nearest,
        "nearest_total": nearest_total,
        "left_out": _left_out(survivors, ranking, answers, ctx) if short else [],
        "fill": _fill(answers, ctx, verified, custom) if short else {},
        "budget": _within_budget(codes, answers, ctx),
        "very": _very(survivors, answers, ctx, verified, custom),
        "livable": len(listed),
        "kept": sum(1 for code in listed if code in kept and code not in survivors),
    }


def _table(head, rows):
    lines = ["| " + " | ".join(head) + " |", "| :--- |" + " ---: |" * (len(head) - 1)]
    return lines + ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows] + [""]


def _livable_lines(result):
    """What the ranking will list, and why that differs from the countries that meet every condition."""
    text = (f"The ranking will list {result['livable']} of {result['total']}. It leaves out your current country, "
            "your blacklist, the automatic exclusions, countries that do not admit your passport and countries "
            "with no residence route that fits.")
    if result["kept"]:
        missing = "misses" if result["kept"] == 1 else "miss"
        text += f" It includes {result['kept']} you kept that {missing} a condition."
    lines = [text, ""]
    if result["before"]:
        lines += [f"Left out before your conditions count: {', '.join(result['before'])}.", ""]
    if result["gap"]:
        which = " by the ranking" if result["conflict"] else ", though they meet every condition"
        lines += [f"Also left out{which}: {', '.join(result['gap'])}.", ""]
    return lines


def _budget_lines(result):
    budget = result["budget"]
    if not budget:
        return []
    return [f"{budget.get('what', 'living cost').capitalize()} within your budget of {budget['usd']:,.0f} USD a month: {budget['count']} of "
            f"{result['total']} countries, {budget['unknown']} of them only because the fact is missing.", ""]


def _counted(found):
    """"5: Zambia, Rwanda, Benin", or "0"."""
    return f"{len(found)}: {', '.join(found[:FILL_NAMED])}" if found else "0"


def _short_list_lines(result, labels):
    lines = []
    left_out = result["left_out"]
    if left_out:
        lines += ["These countries meet every condition and are still left out:", ""]
        lines += [f"- {r['name']}: {r['reason']}" for r in left_out[:NAMED]] + [""]
        if len(left_out) > NAMED:
            lines += [f"{len(left_out)} in total, the first {NAMED} are named.", ""]
    if result["fill"]:
        lines += ["## What would fill the list", "",
                  'Countries the ranking lists when only that one "must have" becomes "very important", '
                  f"with the names of the first {FILL_NAMED} by total.", ""]
        names = {key: labels[key].split(", estimate")[0] if key.startswith("custom:") else key.replace("_", " ")
                 for key in result["fill"]}
        lines += _table(("Make this very important", "Countries the ranking lists"),
                        [(names[key], _counted(found)) for key, found in result["fill"].items()])
    return lines


def _nearest_lines(result, labels):
    total, nearest = result["nearest_total"], result["nearest"]
    missed = len(nearest[0]["keys"])
    subject = "1 country misses" if total == 1 else f"{total} countries miss"
    first = f", the first {len(nearest)}" if total > len(nearest) else ""
    lines = [f"{subject} {missed} of your conditions{first}:", ""]
    for country in nearest:
        parts = [labels[k] + (f" ({country['above']:,} USD above)" if k == "cost" else "") for k in country["keys"]]
        lines.append(f"- {country['name']}: " + "; ".join(parts))
    return lines + [""]


def _missing(result):
    n = result["met_unknown"]
    return f", {n} of them only because a fact is missing" if n else ""


def rarity_md(result):
    total = result["total"]
    labels = {row["key"]: row["label"] for row in result["alone"]}
    lines = ["# How many countries meet your conditions", ""]
    if not labels:
        lines += [f'Your answers set no "must have" condition to count, so all {total} countries with data pass.', ""]
    else:
        lines += [f'Counted over {total} countries with data, using your "must have" answers.', "",
                  "## Each condition alone", ""]
        lines += _table(("Condition", "Countries that meet it", "Of those, only because a fact is missing"),
                        [(r["label"], f"{r['count']} of {total}", r["unknown"]) for r in result["alone"]])
        lines += ["## All together", "", "Added one at a time, the one that leaves the fewest countries first.", ""]
        lines += _table(("Condition added", "Countries left"),
                        [(labels[r["key"]], f"{r['left']} of {total}") for r in result["together"]])
    met = result["together"][-1]["left"] if result["together"] else total
    lines += _budget_lines(result)
    if result["conflict"]:
        lines += ["## No country meets every condition", "",
                  "Smallest set of conditions that no country meets together:", ""]
        lines += [f"- {labels[key]}" for key in result["conflict"]] + [""]
        if any(result["restored"].values()):
            lines += _table(("If you drop", "Countries that meet all the other conditions"),
                            [(labels[key], f"{n} of {total}") for key, n in result["restored"].items()])
            lines += ["These counts are before the automatic exclusions, the route check, your blacklist and the "
                      "rule on countries no better than home.", ""]
        else:
            lines += ["Dropping one condition is not enough.", ""]
        if result["nearest"]:
            lines += _nearest_lines(result, labels)
        lines += _livable_lines(result)
        return "\n".join(lines + _short_list_lines(result, labels))
    if labels:
        lines += [f"**{met} of {total}** countries meet every condition{_missing(result)}.", ""]
    lines += _livable_lines(result)
    lines += _short_list_lines(result, labels)
    very = result["very"]
    if very:
        lines += [f'Of the {very["of"]} that meet every condition, {very["count"]} score {VERY_SCORE} or more '
                  'on every "very important" category.', ""]
    return "\n".join(lines)
