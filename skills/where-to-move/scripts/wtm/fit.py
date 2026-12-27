"""Whether the way a person wants to live fits what they can spend, in numbers."""

from statistics import median_low

from .lifestyle import AREA, FOOD, HOUSING, REFERENCE, TRANSPORT, complete
from .scoring import household_size, live_cost, model_cost
from .study import cost_words

# How many of the first ranked countries the answer is about.
FIRST = 10
# Above this share of the budget a cost is called tight.
TIGHT = 0.9
# A step down that saves less than this many USD is not worth a word.
LEAST_SAVING = 10
# The values of each part, from the lowest to the highest.
STEPS = {"housing": tuple(HOUSING), "area": tuple(AREA), "food": tuple(FOOD), "transport": tuple(TRANSPORT)}
WORDS = {
    "shared_room": "a shared room", "own_room": "a room of your own in a shared flat", "own_flat": "own flat",
    "cheapest": "an area with the lowest rents", "ordinary": "ordinary area", "modern": "modern area",
    "cook": "cooking most days", "mixed": "cooking and eating out about equally", "eat_out": "mostly eating out",
    "public": "public transport", "taxi": "taxis and ride apps", "car": "own car",
}
SAVER = {"housing": "shared_room", "area": "cheapest", "food": "cook", "transport": "public"}
COMFORT = {"housing": "own_flat", "area": "modern", "food": "eat_out", "transport": "taxi"}


def assumes(answers):
    """The line that says what the cost number stands for."""
    style = answers.get("lifestyle")
    model = "price levels (rent, food and transport from 2021, moved to the cost year)" if style else "price levels"
    return (f"Living cost assumes: {', '.join(WORDS[value] for value in complete(style).values())}, in a mid-sized "
            f"city. A model from {model}, not a survey.")


def _lowest_housing(answers):
    """A couple does not share a room with others, and a family needs a flat."""
    adults, children = household_size(answers)
    if children or adults > 2:
        return "own_flat"
    return "own_room" if adults == 2 else "shared_room"


def _living(country, answers, style):
    return model_cost(country, dict(answers, lifestyle=style))


def three(country, answers):
    """(saver, their own way, comfortable) USD a month for the household, by the model. None without a cost on file."""
    styles = dict(SAVER, housing=_lowest_housing(answers)), complete(answers.get("lifestyle")), COMFORT
    costs = [_living(country, answers, style) for style in styles]
    return None if None in costs else tuple(round(cost) for cost in costs)


def _given_up(style):
    """The parts they would give up."""
    if style.get("flex") not in ("some", "save"):
        return ()
    return (style.get("flex_on") if style["flex"] == "some" else None) or tuple(REFERENCE)


def _savings(country, answers, parts):
    """[(part, the next lower value, USD a month it saves)], largest first."""
    style = complete(answers["lifestyle"])
    now, found = _living(country, answers, style), []
    for part in parts:
        place = STEPS[part].index(style[part])
        lowest = STEPS[part].index(_lowest_housing(answers)) if part == "housing" else 0
        if place <= lowest or now is None:
            continue
        lower = STEPS[part][place - 1]
        saved = round(now - _living(country, answers, dict(style, **{part: lower})))
        if saved >= LEAST_SAVING:
            found.append((part, lower, saved))
    return sorted(found, key=lambda s: -s[2])


def _steps(savings):
    return ", ".join(f"{part} ({WORDS[value]}) {usd:,}" for part, value, usd in savings)


def _model_note(live):
    return " These savings compare two model amounts, the cost there was read live." if live else ""


def savings_line(code, country, answers, ctx):
    """What each step down saves in this country, also for parts they want to keep, because they asked about it."""
    found = _savings(country, answers, REFERENCE) if answers.get("lifestyle") else []
    note = _model_note(live_cost(code, answers, ctx) is not None)
    return f"One step down there saves about: {_steps(found)}.{note}" if found else None


def fit(ranked, answers, ctx):
    """What their way of living costs among the first ranked countries, next to the budget. None without a lifestyle
    or without a cost."""
    priced = [row for row in ranked[:FIRST] if row.cost is not None]
    if not answers.get("lifestyle") or not priced:
        return None
    middle = median_low(row.cost for row in priced)
    row, budget = next(r for r in priced if r.cost == middle), answers.get("budget_usd") or None
    state = None
    if budget:
        state = "over" if middle > budget else "tight" if middle > round(TIGHT * budget, 2) else "fits"
    counted = {"fees": True} if cost_words(answers) != "living cost" else {}
    return {**counted, "middle": middle, "country": row.name, "first": min(FIRST, len(ranked)), "shown": len(priced),
            "live": live_cost(row.code, answers, ctx) is not None, "budget": budget, "within": [r.name for r in priced if budget and r.cost <= budget], "state": state,
            "savings": _savings(ctx.countries[row.code], answers,
                                                                       _given_up(answers["lifestyle"]))}


def fit_lines(found):
    """The section of ranking.md, before every table."""
    if found is None:
        return []
    known = "" if found["shown"] == found["first"] else f" ({found['shown']} of them have a cost on file)"
    what = "The way you want to live, with the fees," if found.get("fees") else "The way you want to live"
    text = (f"{what} costs about {found['middle']:,} USD a month in the middle one, by cost, of "
            f"the first {found['first']}{known}.")
    lines = ["## Your lifestyle and your budget", ""]
    if found["state"] is None:
        return [*lines, text, ""]
    within, budget = found["within"], found["budget"]
    where = "all of them" if len(within) == found["shown"] else (
        f"{len(within)} of them: {', '.join(within)}" if within else "none of them")
    lines.append(f"{text} Your budget is {budget:,.0f} USD. It fits in {where}.")
    left = round(budget - found["middle"])
    if found["state"] == "over":
        lines.append(f"That is {-left:,} USD a month over the budget.")
    elif found["state"] == "tight" and not left:
        lines.append("That leaves nothing, the budget is used up.")
    else:
        lines.append(f"That leaves {left:,} USD a month"
                     + (", less than a tenth of the budget." if found["state"] == "tight" else "."))
    if found["savings"] and found["state"] != "fits":
        lines.append(f"One step down in {found['country']} saves about: {_steps(found['savings'])}."
                     + _model_note(found["live"]))
    return [*lines, ""]
