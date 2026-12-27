"""Shared builders for the study path tests."""

import copy
import dataclasses

from tests import helpers
from tests.scoring_helpers import answers, context
from wtm import data
from wtm.constants import CATEGORY_KEYS

STUDY = {"lead": "balance", "degree": "master", "field": "data science", "field_area": "maths_computing",
         "funding": "partial", "after": "stay"}


def load(name):
    return data.load_json(helpers.FIXTURES / f"{name}.json")


def study_context(**changes):
    """The invented countries with study data. Not prepared for a person."""
    ctx = dataclasses.replace(context(), study=load("study")["countries"], schemes=load("scholarships"),
                              groups=load("country-groups"), universities=load("universities"))
    return dataclasses.replace(ctx, **changes)


def student(**changes):
    """Somebody from Côte Test who wants a master's. Keys of `study` go into it, the others into the answers."""
    keys = {k: changes.pop(k) for k in list(changes) if k in ("lead", "then", "degree", "field_group", "field_area",
            "funding", "after", "learn_first", "start", "work_years")}
    base = {"nationalities": ["DD"], "current_country": "DD", "languages": ["en"], "income_source": "student",
            "monthly_income_usd": 0, "savings_usd": 4000, "budget_usd": 1000}
    out = answers(**dict(base, **changes), study={k: v for k, v in dict(STUDY, **keys).items() if v is not None})
    if out["study"]["funding"] == "full":
        out.pop("budget_usd")
    levels = dict(dict.fromkeys(CATEGORY_KEYS, "none"), study="very",
                  cost="none" if out["study"]["funding"] == "full" else "very")
    out["importance"] = dict(levels, **changes.get("importance", {}))
    return copy.deepcopy(out)


def give_study_route(ctx, code, funds, leads=False):
    """Adds a study route to one of the invented countries, which have none."""
    ctx.countries[code]["facts"]["residence_routes"]["value"].append(
        {"type": "study", "min_income_usd_month": None, "min_funds_usd": funds, "min_investment_usd": None,
         "min_age": None, "leads_to_pr": leads, "excluded_nationalities": []})
    return ctx
