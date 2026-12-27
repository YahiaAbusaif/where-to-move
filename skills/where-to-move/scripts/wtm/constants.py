"""Fixed names and value sets shared by the engine."""

# Where the data has no living cost, the one of a neighbour with a similar income stands in. Not always the nearest
# capital: by distance Monaco would take Switzerland.
COST_LIKE = {"AF": "PK", "CU": "DO", "GN": "SL", "KP": "CN", "LI": "CH", "MC": "FR", "MM": "LA", "PS": "JO", "SO": "ET",
             "TM": "UZ", "VA": "IT", "VE": "CO", "YE": "DJ"}
CATEGORY_KEYS = (
    "entry",
    "residence",
    "citizenship",
    "cost",
    "taxes",
    "economy",
    "jobs",
    "rule_of_law",
    "safety",
    "culture",
    "religion",
    "language",
    "services",
    "climate",
    "distance",
    "ownership",
)



def category_keys(answers):
    """The categories of this person: `study` counts only for somebody who wants a degree abroad."""
    return CATEGORY_KEYS + (("study",) if answers.get("study") else ())


IMPORTANCE_SHARES = {"must": 3, "very": 3, "nice": 1, "none": 0}

CULTURE_REGIONS = (
    "western",
    "eastern_european",
    "middle_eastern_arab",
    "east_asian",
    "southeast_asian",
    "south_asian",
    "latin_american",
    "african",
    "caucasus_central_asian",
    "oceanian",
)

# The starting profiles in data/personas.json.
# The first four are offered at the start. "student" goes with the key `study`.
PERSONAS = ("early_career", "family", "retired", "remote_worker", "student")

# "none" and "other" (a mix) appear in religion shares but are not faiths.
FAITHS = ("muslim", "christian", "jewish", "hindu", "buddhist")

ROUTE_TYPES = (
    "digital_nomad",
    "self_employed",
    "retirement",
    "passive_income",
    "investor",
    "job_seeker",
    "work_permit",
    "study",
)

_LATIN_AMERICA = ("AR", "BO", "BR", "CL", "CO", "CR", "CU", "DO", "EC", "SV", "GT", "HN", "MX", "NI", "PA", "PY",
                  "PE", "UY", "VE")
_EU = ("AT", "BE", "BG", "CY", "CZ", "DE", "DK", "EE", "ES", "FI", "FR", "GR", "HR", "HU", "IE", "IT", "LT", "LU",
       "LV", "MT", "NL", "PL", "PT", "RO", "SE", "SI", "SK")
# Fewer years to citizenship for some passports: (years, passports). The text is in the source of the stored fact.
NATIONALITY_YEARS = {
    "ES": (2, _LATIN_AMERICA + ("AD", "GQ", "PH", "PT")),
    "PT": (7, _EU + ("AO", "BR", "CV", "GQ", "GW", "MZ", "ST", "TL")),
}

TIERS = ("A", "B", "C")

# Calibrated 2026-12 on World Bank WGI scores (python -m tools.bands): rule of law p80, p60, p40, p20; stability p60, p30.
WGI_RL_BANDS = (72.7, 61.9, 51.1, 41.3)
STABILITY_BANDS = (71.6, 57.9)
# Justice, calibrated 2026-12 (python -m tools.bands): p80, p60, p40, p20 of each score, and the value one third of
# the way up, at or below which a "must have" fails.
CPI_BANDS = (60, 45, 34, 26)
EQUAL_LAW_BANDS = (0.905, 0.807, 0.605, 0.336)
VOICE_BANDS = (74.3, 62.1, 49.3, 35.1)
LOWEST_THIRD = {"cpi": 33, "wgi_rule_of_law": 48.1, "equal_law_index": 0.545, "voice_score": 44.0}

# Quality floor, calibrated 2026-12 at p20 of each fact (python -m tools.bands). A country below FLOOR_COUNT
# or more of these limits is proposed for exclusion.
FLOOR_LIMITS = {
    "political_stability_pct": 53.1,
    "wgi_rule_of_law": 41.3,
    "healthcare_index": 5.2,
    "utilities_index": 5.5,
}
FLOOR_COUNT = 3

# Where the world's top fifth starts, calibrated 2026-12 at p80 of each fact (python -m tools.bands). A country from
# here up is never "no better than home".
TOP_FIFTH = {"healthcare_index": 8.2, "schools_index": 6.4, "utilities_index": 9.6}

# How much of every 100 USD may go to taxes before a taxes "must have" fails. "high_ok" has no limit.
TAX_LIMITS = {"low": 20, "balanced": 30}
# The yearly incomes in USD the share of income tax is stored for.
INCOME_LEVELS = ("12000", "36000", "72000")
# The estimate from 0 to 10 an extra category needs to meet a "must have".
CUSTOM_PASS = 4
# The score from 0 to 10 a chosen service needs to meet a "must have".
SERVICE_PASS = 4

# Each spec: kind, plus optional "nullable", "min", "max", "values", "keys" (all required), "some_of" (one or more).
FACT_SPECS = {
    "pr_path": {"kind": "bool"},
    "pr_years": {"kind": "int", "nullable": True, "min": 0},
    "naturalization_years": {"kind": "int", "nullable": True, "min": 0},
    "dual_citizenship": {"kind": "enum", "values": ("yes", "restricted", "no")},
    "citizenship_by_birth": {"kind": "enum", "values": ("yes", "conditional", "no")},
    "children_follow": {"kind": "enum", "nullable": True, "values": ("yes", "later", "no")},
    "spouse_follows": {"kind": "dict_enum", "nullable": True, "values": ("with_you", "later", "no"),
                       "keys": ("wife", "husband")},
    "cost_single_usd": {"kind": "number", "min": 0},
    "housing_level": {"kind": "number", "min": 0},
    "price_levels": {"kind": "dict_number", "min": 0, "some_of": ("food", "eating_out", "transport")},
    "out_of_pocket_pct": {"kind": "number", "min": 0, "max": 100},
    "tax_revenue_pct_gdp": {"kind": "number", "min": 0, "max": 100},
    "sales_tax_pct": {"kind": "number", "nullable": True, "min": 0, "max": 60},
    "income_tax_pct": {"kind": "dict_number", "nullable": True, "min": 0, "max": 80, "keys": INCOME_LEVELS},
    "foreign_income_taxed": {"kind": "dict_enum", "values": ("yes", "remitted", "no", "unclear"),
                             "keys": ("work", "pension")},
    "import_tariff_pct": {"kind": "number", "min": 0, "max": 100},
    "currency_change_5y_pct": {"kind": "number"},
    "inflation_pct": {"kind": "number"},
    "unemployment_pct": {"kind": "number", "min": 0, "max": 100},
    "foreign_job_openness": {"kind": "int", "min": 0, "max": 2},
    "cpi": {"kind": "int", "min": 0, "max": 100},
    "wgi_rule_of_law": {"kind": "number", "nullable": True, "min": 0, "max": 100},
    "equal_law_index": {"kind": "number", "min": 0, "max": 1},
    "voice_score": {"kind": "number", "min": 0, "max": 100},
    "homicide_rate": {"kind": "number", "min": 0},
    "conflict_risk": {"kind": "enum", "values": ("none", "tension", "active_war")},
    "political_stability_pct": {"kind": "number", "min": 0, "max": 100},
    "sanctions_daily_life": {"kind": "bool"},
    "culture_regions": {"kind": "list_enum", "values": CULTURE_REGIONS},
    "religion_shares": {"kind": "dict_number", "min": 0, "max": 1},
    "worship_access": {"kind": "dict_enum", "values": ("many", "some", "one", "none")},
    "religious_restrictions": {"kind": "enum", "values": ("none", "some", "high")},
    "majority_practice_restricted": {"kind": "bool", "nullable": True},
    "languages": {"kind": "languages"},
    "healthcare_index": {"kind": "number", "min": 0, "max": 10},
    "schools_index": {"kind": "number", "min": 0, "max": 10},
    "utilities_index": {"kind": "number", "min": 0, "max": 10},
    "transport_index": {"kind": "number", "min": 0, "max": 10},
    "climate": {"kind": "list_enum", "values": ("cold", "mild", "warm_hot")},
    "coldest_month_c": {"kind": "number"},
    "hottest_month_c": {"kind": "number"},
    "coast": {"kind": "bool"},
    "mountains": {"kind": "bool"},
    "forests": {"kind": "bool"},
    "foreign_property": {"kind": "enum", "values": ("free", "restricted", "no")},
    "business_without_partner": {"kind": "bool"},
    "residence_routes": {"kind": "routes"},
    "collapsed_services": {"kind": "bool"},
    "short_stay_zone": {"kind": "enum", "nullable": True, "values": ("schengen", "ca4")},
}

# Facts each category reads, used to flag stale data on ranked countries.
CATEGORY_FACTS = {
    "entry": (),
    "residence": ("pr_path", "pr_years"),
    "citizenship": ("naturalization_years", "dual_citizenship"),
    "cost": ("cost_single_usd",),
    "taxes": ("sales_tax_pct", "income_tax_pct", "foreign_income_taxed", "import_tariff_pct"),
    "economy": ("currency_change_5y_pct", "inflation_pct"),
    "jobs": ("foreign_job_openness", "unemployment_pct"),
    "rule_of_law": ("cpi", "wgi_rule_of_law", "equal_law_index", "voice_score"),
    "safety": ("homicide_rate", "conflict_risk", "political_stability_pct"),
    "culture": ("culture_regions",),
    "religion": ("religion_shares", "worship_access", "religious_restrictions", "majority_practice_restricted"),
    "language": ("languages",),
    "services": ("healthcare_index", "schools_index", "utilities_index", "transport_index"),
    "climate": ("climate", "coast", "mountains", "forests"),
    "distance": (),
    "ownership": ("foreign_property", "business_without_partner"),
    # Its facts are in study.json, see study.py.
    "study": (),
}

DEGREES = ("bachelor", "master")
# The main fields of the university data.
AREAS = ("health", "life_earth", "maths_computing", "physical_engineering", "social_humanities")
LEADS = ("scholarship", "budget", "university", "balance", "value")
# The answers under `study`. The first five are needed.
STUDY_CHOICES = {
    "lead": LEADS,
    "degree": DEGREES,
    "funding": ("self", "partial", "full"),
    "after": ("stay", "return", "open"),
    "then": LEADS,
    "field_group": ("medicine", "other"),
    "field_area": AREAS,
}
STUDY_NEEDED = ("lead", "degree", "field", "funding", "after")
STUDY_TEXTS = ("field", "field_why", "language_tests", "grade", "background")
STUDY_KEYS = (*STUDY_CHOICES, *STUDY_TEXTS, "learn_first", "start", "work_years", "other_fields")
# The facts of study.json. Each of them may be a stored null.
STUDY_SPECS = {
    "teaching": {"kind": "teaching"},
    "equal_treatment": {"kind": "equal"},
    "work_hours": {"kind": "int", "min": 0, "max": 168},
    "stay_after_months": {"kind": "by_degree", "number": "int", "min": 0},
    "proof_funds_usd": {"kind": "number", "min": 0},
    "degree_years": {"kind": "by_degree", "number": "number", "min": 1, "max": 8},
}
