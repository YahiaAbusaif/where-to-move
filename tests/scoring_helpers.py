"""Shared builders for scoring, knockout and rank tests."""

import copy
import datetime

from tests import helpers
from wtm import data, visa
from wtm.scoring import make_context

PREF_KEYS = {
    "entry_max",
    "citizenship_within",
    "keep_nationality",
    "taxes",
    "cultures",
    "religion_env",
    "language",
    "services",
    "climate",
    "nature",
    "max_flight_hours",
    "ownership",
    "justice",
    "health_costs",
    "safety_limit",
    "family_citizenship",
}

BASE_ANSWERS = {
    "nationalities": ["ZZ"],
    "current_country": "AA",
    "job": "tester",
    "languages": ["en"],
    "income_source": "remote_job",
    "monthly_income_usd": 3000,
    "income_band_max": None,
    "savings_usd": 10000,
    "savings_band_max": None,
    "budget_usd": 2000,
    "need_local_job": "no",
    "career_change": "no",
    "age_band": "30_44",
    "family": "single",
    "spouse_nationalities": [],
    "religion": "none",
    "why_move": [],
    "stay": "over_5y",
    "importance": {},
    "preferences": {},
    "custom_categories": [],
    "blacklist": [],
    "auto_exclusions_kept": [],
}

TODAY = datetime.date(2026, 12, 21)


def country(**facts):
    return {
        "name": "Testland",
        "capital": {"name": "Test City", "lat": 0.0, "lon": 0.0},
        "facts": {
            k: {"value": v, "date": "2026-02", "source": "test", "tier": "A"} for k, v in facts.items()
        },
    }


def answers(**overrides):
    a = copy.deepcopy(BASE_ANSWERS)
    for k, v in overrides.items():
        if k in PREF_KEYS:
            a["preferences"][k] = v
        else:
            a[k] = v
    return a


def free_movement():
    return data.load_free_movement(helpers.FIXTURES / "free-movement.json")


def context(strength=None, agreements=()):
    countries = data.load_countries(helpers.FIXTURES / "countries.json")
    languages = data.load_languages(helpers.FIXTURES / "languages.json")
    matrix = visa.load_visa_matrix(helpers.FIXTURES / "visa.csv")
    ctx = make_context(countries, languages, matrix, TODAY, agreements=agreements,
                       visa_days=visa.load_visa_days(helpers.FIXTURES / "visa.csv"))
    if strength is not None:
        ctx.strength = strength
    return ctx
