"""Each country's numbers next to the numbers of the home country."""

from .data import fact, has_fact
from .fit import assumes
from .home import reference, reference_code
from .knockouts import route_no_pr, route_text, ways_in
from .scoring import FAMILY_FACTS, chosen_family, citizenship_years, like_words, living_cost
from .study_report import after_words, compared_rows
from .taxes import tax_take

NO_DATA = "no data"
NO_PATH = "no path"
# Added to a number of years that starts only with another way in than theirs.
OTHER_WAY = ", not by your way in"
# The ratios between two countries that say how much rents differ.
HOUSING_RATIOS = ("cost_single_usd", "housing_level")
ONE_RATIO_SPREAD = 0.3
NOTES = (
    "Housing figures are national averages with long-standing tenants, so a newcomer usually pays more.",
    "Temperatures hide differences inside large countries.",
    "Taxes are an estimate without social contributions and special regimes, not a tax bill.",
)
# (label, fact, what the fact is multiplied by before it is shown), after the two money rows.
ROWS = (
    ("Homicides per 100,000", "homicide_rate", 1),
    ("Conflict", "conflict_risk", None),
    ("Political stability, 0 to 100", "political_stability_pct", 1),
    ("Corruption index, 0 to 100, higher is less corrupt", "cpi", 1),
    ("Rule of law, 0 to 100", "wgi_rule_of_law", 1),
    ("Equality before the law, 0 to 100", "equal_law_index", 100),
    ("Freedom to speak, 0 to 100", "voice_score", 1),
    ("Healthcare coverage, 0 to 100", "healthcare_index", 10),
    ("Schools, 0 to 10", "schools_index", 1),
    ("Health costs patients pay (%)", "out_of_pocket_pct", 1),
    ("Power, water and internet, 0 to 100", "utilities_index", 10),
    ("Unemployment (%)", "unemployment_pct", 1),
    ("Inflation (%)", "inflation_pct", 1),
    ("Coldest month (°C)", "coldest_month_c", 1),
    ("Hottest month (°C)", "hottest_month_c", 1),
)


SECOND_PASSPORT = "You may keep your other passport"
SECOND_PASSPORT_WORDS = {"yes": "yes", "restricted": "with limits", "no": "no"}
WAYS_HEADING = "## What the way in asks for"
WAYS_NOTE = "The stored text on the residence routes of each country. It covers all of them, not only yours."
FAMILY_NOTE = '"Later" means a separate step after you are a citizen.'
FAMILY_WORDS = {"with_you": "with you", "later": "later", "no": "no"}
# (label, fact, the words for each of its values)
FAMILY_ROWS = (
    ("A child born there is a citizen", "citizenship_by_birth",
     {"yes": "yes", "conditional": "only if a parent lives there legally", "no": "no"}),
    ("Your children become citizens", "children_follow", {"yes": "with you", "later": "later", "no": "no"}),
    ("Your wife or husband becomes a citizen", "spouse_follows", FAMILY_WORDS),
)


def _round10(value):
    return int(value / 10 + 0.5) * 10


def housing_range(rent, country, home):
    """(low, high) monthly rent in `country` for housing like the one that costs `rent` in `home`."""
    pairs = ((fact(country, key), fact(home, key)) for key in HOUSING_RATIOS)
    ratios = sorted(there / here for there, here in pairs if there is not None and here)
    if not rent or not ratios:
        return None
    if len(ratios) == 1:
        middle = rent * ratios[0]
        low, high = middle * (1 - ONE_RATIO_SPREAD), middle * (1 + ONE_RATIO_SPREAD)
    else:
        low, high = rent * ratios[0], rent * ratios[-1]
    return _round10(low), _round10(high)


def _money(value):
    return NO_DATA if value is None else f"{value:,.0f}"


def _times(there, home):
    if there is None or not home:
        return NO_DATA
    return "same" if there == home else f"{there / home:.1f} times"


def _living_cost(code, country, home, answers, ctx):
    there = living_cost(code, country, answers, ctx)
    here = living_cost(reference_code(answers), home, answers, ctx)
    return _money(there) + like_words(code, country, answers, ctx), _money(here), _times(there, here)


def _housing(code, country, answers, ctx):
    """The rent question is about the country they live in, so the range starts from that one even when
    another country is home, and the home column then says where the rent is paid."""
    rent = answers.get("rent_now_usd") or None
    current = answers.get("current_country")
    lives_in = ctx.countries.get(current, {})
    paid = _money(rent)
    if rent and reference_code(answers) != current:
        paid = f"{paid} in {lives_in.get('name', current)}"
    if code == current:
        return _money(rent), paid, "same" if rent else NO_DATA
    found = housing_range(rent, country, lives_in)
    if found is None:
        return NO_DATA, paid, NO_DATA
    low, high = found
    there = _money(low) if low == high else f"{_money(low)} to {_money(high)}"
    lowest, highest = f"{low / rent:.1f}", f"{high / rent:.1f}"
    against = lowest if lowest == highest else f"{lowest} to {highest}"
    return there, paid, f"{against} times"


def _shown(value, factor):
    """The number as printed, and the number itself so the difference matches what is read."""
    if value is None:
        return NO_DATA, None
    if factor is None:
        return value.replace("_", " "), value
    number = round(value * factor, 2)
    return f"{number:g}", number


def _number_row(key, factor, country, home):
    there, there_value = _shown(fact(country, key), factor)
    here, here_value = _shown(fact(home, key), factor)
    if there_value is None or here_value is None:
        return there, here, NO_DATA
    if there_value == here_value:
        return there, here, "same"
    if factor is None:
        return there, here, "different"
    return there, here, f"{round(there_value - here_value, 2):+g}"


def _tax_row(country, home, answers):
    """What income tax, sales tax and customs take there, and from their income at home."""
    there, here = (take and round(take.total) for take in (tax_take(country, answers), tax_take(home, answers, True)))
    if there is None or here is None:
        return *(NO_DATA if v is None else f"{v}" for v in (there, here)), NO_DATA
    return f"{there}", f"{here}", "same" if there == here else f"{there - here:+d}"


def _family_value(value, words, spouses):
    if value is None:
        return NO_DATA
    if isinstance(value, dict):
        return ", ".join(f"{spouse} {words[value[spouse]]}" for spouse in spouses)
    return words[value]


def _family_row(key, words, spouses, country, home):
    there, here = (_family_value(fact(c, key), words, spouses) for c in (country, home))
    if NO_DATA in (there, here):
        return there, here, NO_DATA
    return there, here, "same" if there == here else "different"


def _family_rows(code, answers, country, home):
    """Only the points they chose, and none where they hold the passport already."""
    if code in answers.get("nationalities", []):
        return
    chosen = chosen_family(answers)
    facts = {FAMILY_FACTS[point][0] for point in chosen}
    spouses = [FAMILY_FACTS[point][1] for point in chosen if FAMILY_FACTS[point][1]]
    for label, key, words in FAMILY_ROWS:
        if key in facts:
            yield (label, *_family_row(key, words, spouses, country, home))


def _years_to_residence(_code, country, _answers):
    if not has_fact(country, "pr_path"):
        return NO_DATA
    if not fact(country, "pr_path"):
        return NO_PATH
    years = fact(country, "pr_years")
    if years is None:
        return NO_DATA
    return "from the start, on some routes" if years == 0 else f"{years:g}"


def _years_to_citizenship(code, country, answers):
    if not has_fact(country, "naturalization_years"):
        return NO_DATA
    years = citizenship_years(code, country, answers)
    return NO_PATH if years is None else f"{years:g}"


def _years_rows(code, answers, country, ctx):
    """Years count for a foreigner, so the home country gets no number."""
    held = code in answers.get("nationalities", [])
    no_pr = route_no_pr(code, country, answers, ctx.free_movement)
    for label, years in (("Years to permanent residence", _years_to_residence),
                         ("Years to citizenship", _years_to_citizenship)):
        shown = "you hold the passport" if held else years(code, country, answers)
        if no_pr and shown not in (NO_DATA, NO_PATH):
            later = after_words(code, country, answers, ctx)
            shown = later if later and fact(country, "pr_years") == 0 and years is _years_to_residence else (
                shown + (f", {later}" if later else OTHER_WAY))
        yield label, shown, "not compared", "not compared"


def _second_passport_rows(code, answers, country):
    """The law there about a second nationality, for a person who counts citizenship."""
    if code in answers.get("nationalities", []) or answers.get("importance", {}).get("citizenship", "none") == "none":
        return
    value = fact(country, "dual_citizenship")
    yield (SECOND_PASSPORT, SECOND_PASSPORT_WORDS.get(value, NO_DATA), "not compared", "not compared")


def _ways_section(codes, answers, ctx):
    """What stands behind each way in, so that a permit meant for somebody else is seen before it is shown."""
    lines = []
    for code in codes:
        country = ctx.countries[code]
        text, ways = (part(code, country, answers, ctx.free_movement) for part in (route_text, ways_in))
        if text and ways:
            lines.append(f"- **{country['name']}**, {'; '.join(ways)}: {text}")
    return [WAYS_HEADING, "", WAYS_NOTE, "", *lines, ""] if lines else []


def _rows(code, answers, ctx):
    country = ctx.countries[code]
    home = reference(answers, ctx) or {}
    yield ("Living cost for the household a month (USD)", *_living_cost(code, country, home, answers, ctx))
    yield ("Housing like yours a month (USD), average of long-standing tenants", *_housing(code, country, answers, ctx))
    yield ("Taxes out of every 100 USD", *_tax_row(country, home, answers))
    for label, key, factor in ROWS:
        yield (label, *_number_row(key, factor, country, home))
    yield from compared_rows(code, answers, ctx)
    yield from _years_rows(code, answers, country, ctx)
    yield from _second_passport_rows(code, answers, country)
    yield from _family_rows(code, answers, country, home)


def _notes(codes, answers, ctx):
    notes = [assumes(answers), *NOTES]
    if chosen_family(answers) and set(codes) - set(answers.get("nationalities", [])):
        notes.append(FAMILY_NOTE)
    current = answers.get("current_country")
    if reference_code(answers) != current:
        name = ctx.countries.get(current, {}).get("name", current)
        notes.append(f"Housing is compared with the rent you pay now in {name}.")
    return notes


def comparison_md(codes, answers, ctx):
    """One table per country: its number, the home number and the difference."""
    home = reference(answers, ctx) or {}
    home_name = home.get("name", reference_code(answers))
    lines = ["# Comparison", "", f"Home is {home_name}.", ""]
    for i, code in enumerate(codes):
        name = ctx.countries[code]["name"]
        lines += [
            f"## {name} compared with {home_name}",
            "",
            f"| Measure | {name} | Home ({home_name}) | Against home |",
            "| :--- | ---: | ---: | ---: |",
        ]
        lines += [f"| {' | '.join(row)} |" for row in _rows(code, answers, ctx)]
        lines.append("")
        if i == 0:
            lines += [f"- {note}" for note in _notes(codes, answers, ctx)] + [""]
    lines += _ways_section(codes, answers, ctx)
    return "\n".join(lines)
