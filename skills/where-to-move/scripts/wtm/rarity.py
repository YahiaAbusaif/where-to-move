"""How many countries meet the person's "must have" conditions, alone and together.

Each condition is an integer bitmask over the countries that have facts."""

from itertools import combinations

from .compare import reference_code
from .constants import CATEGORY_KEYS, CUSTOM_PASS, FAITHS, LOWEST_THIRD, SERVICE_PASS, TAX_LIMITS
from .data import fact
from .home import FIXED_LIMIT, LIMITS, reference
from .knockouts import (
    JUSTICE_LABELS,
    MAJORITY_ASKED,
    justice_musts,
    part_fail,
    part_unknown,
)
from .rank import rank
from .scoring import JUSTICE_FACTS, score_category

NEAREST = 5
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
        return one(budget and f"living cost of your household within {budget:,.0f} USD a month")
    if category == "taxes":
        limit = TAX_LIMITS.get(prefs.get("taxes", "balanced"))
        return one(limit and f"tax revenue of {limit}% of GDP or less")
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
    labels = {"property": "foreigners can buy property", "business": "a business needs no local partner"}
    return [(part, part, label) for part, label in labels.items() if part in (prefs.get("ownership") or [])]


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
           for category in CATEGORY_KEYS if importance.get(category) == "must"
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


def _nearest(masks, codes, listable, ctx):
    """Of the countries the ranking could list, those that miss the fewest conditions, with the ones they miss."""
    missed = {code: [k for k in masks if not masks[k] >> i & 1] for i, code in enumerate(codes) if code in listable}
    fewest = min((len(keys) for keys in missed.values()), default=0)
    found = [{"code": c, "name": ctx.countries[c]["name"], "keys": k} for c, k in missed.items() if len(k) == fewest]
    return sorted(found, key=lambda n: (n["name"], n["code"]))[:NEAREST]


def _very(survivors, answers, ctx, verified, custom):
    """How many survivors score 7 or more on every "very important" category, None when there is none."""
    importance = answers.get("importance", {})
    keys = [k for k in CATEGORY_KEYS if importance.get(k) == "very"]
    mine = [c["key"] for c in answers.get("custom_categories", []) if c.get("importance") == "very"]
    if not keys and not mine:
        return None

    def score(key, code):
        if key in verified.get(code, {}):
            return verified[code][key]
        return score_category(key, code, ctx.countries[code], answers, ctx)

    def high(code):
        values = [score(k, code) for k in keys]
        values += [verified.get(code, {}).get(f"custom:{k}", custom.get(k, {}).get(code)) for k in mine]
        return all(v is not None and v >= VERY_SCORE for v in values)

    return {"count": sum(1 for code in survivors if high(code)), "of": len(survivors)}


def rarity(answers, ctx, verified=None, custom=None):
    verified, custom = verified or {}, custom or {}
    codes = [code for code in sorted(ctx.countries) if ctx.countries[code].get("facts")]
    everyone = (1 << len(codes)) - 1
    masks, alone, labels = {}, [], {}
    for key, label, check in _conditions(answers, ctx, custom):
        results = [check(code, ctx.countries[code]) for code in codes]
        masks[key] = sum(1 << i for i, (met, _unknown) in enumerate(results) if met)
        labels[key] = label
        unknown = sum(1 for met, missing in results if met and missing)
        alone.append({"key": key, "label": label, "count": _count(masks[key]), "unknown": unknown})
    survivors = _members(_meeting(masks, masks, everyone), codes)
    conflict = [] if survivors else _conflict(masks, everyone)
    restored = {key: _count(_meeting(masks, [k for k in masks if k != key], everyone)) for key in conflict}
    # The ranking's own removals. Weights only change the order and the flags, so none are needed.
    listed = [row.code for row in rank(answers, {}, ctx, verified, custom).ranked]
    listable = {row.code for row in rank(_without_musts(answers), {}, ctx).ranked} if conflict else set()
    kept = set(answers.get("kept_countries", []))
    return {
        "total": len(codes),
        "alone": alone,
        "together": _together(masks, everyone),
        "conflict": conflict,
        "restored": restored,
        "nearest": _nearest(masks, codes, listable, ctx),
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
    return [text, ""]


def rarity_md(result):
    total = result["total"]
    labels = {row["key"]: row["label"] for row in result["alone"]}
    lines = ["# How many countries meet your conditions", ""]
    if not labels:
        lines += [f'Your answers set no "must have" condition to count, so all {total} countries with data pass.', ""]
    else:
        lines += [f'Counted over {total} countries with data, using your "must have" answers.', "",
                  "## Each condition alone", ""]
        lines += _table(("Condition", "Countries that meet it", "Of those, only because a number is missing"),
                        [(r["label"], f"{r['count']} of {total}", r["unknown"]) for r in result["alone"]])
        lines += ["## All together", "", "Added one at a time, the one that leaves the fewest countries first.", ""]
        lines += _table(("Condition added", "Countries left"),
                        [(labels[r["key"]], f"{r['left']} of {total}") for r in result["together"]])
    met = result["together"][-1]["left"] if result["together"] else total
    if result["conflict"]:
        lines += ["## No country meets every condition", "",
                  "Smallest set of conditions that no country meets together:", ""]
        lines += [f"- {labels[key]}" for key in result["conflict"]] + [""]
        if any(result["restored"].values()):
            lines += _table(("If you drop", "Countries that meet all the other conditions"),
                            [(labels[key], f"{n} of {total}") for key, n in result["restored"].items()])
            lines += ["These counts are before the automatic exclusions, the route check and your blacklist.", ""]
        else:
            lines += ["Dropping one condition is not enough.", ""]
        if result["nearest"]:
            missed = len(result["nearest"][0]["keys"])
            lines += [f"The countries that come closest miss {missed} of your conditions:", ""]
            lines += [f"- {n['name']}: " + "; ".join(labels[k] for k in n["keys"]) for n in result["nearest"]] + [""]
        if result["livable"]:
            lines += _livable_lines(result)
        return "\n".join(lines)
    if labels:
        lines += [f"**{met} of {total}** countries meet every condition.", ""]
    lines += _livable_lines(result)
    very = result["very"]
    if very:
        lines += [f'Of the {very["of"]} that meet every condition, {very["count"]} score {VERY_SCORE} or more '
                  'on every "very important" category.', ""]
    return "\n".join(lines)
