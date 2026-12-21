"""Fixed names and value sets shared by the engine."""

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

TIERS = ("A", "B", "C")

# Each spec: kind, plus optional "nullable", "min", "max", "values".
FACT_SPECS = {
    "pr_path": {"kind": "bool"},
    "pr_years": {"kind": "int", "nullable": True, "min": 0},
    "naturalization_years": {"kind": "int", "nullable": True, "min": 0},
    "dual_citizenship": {"kind": "enum", "values": ("yes", "restricted", "no")},
    "cost_single_usd": {"kind": "number", "min": 0},
    "tax_revenue_pct_gdp": {"kind": "number", "min": 0, "max": 100},
    "currency_change_5y_pct": {"kind": "number"},
    "inflation_pct": {"kind": "number"},
    "unemployment_pct": {"kind": "number", "min": 0, "max": 100},
    "foreign_job_openness": {"kind": "int", "min": 0, "max": 2},
    "cpi": {"kind": "int", "min": 0, "max": 100},
    "wjp_rule_of_law": {"kind": "number", "nullable": True, "min": 0, "max": 1},
    "homicide_rate": {"kind": "number", "min": 0},
    "conflict_risk": {"kind": "enum", "values": ("none", "tension", "active_war")},
    "political_stability_pct": {"kind": "number", "min": 0, "max": 100},
    "sanctions_daily_life": {"kind": "bool"},
    "culture_regions": {"kind": "list_enum", "values": CULTURE_REGIONS},
    "religion_shares": {"kind": "dict_number", "min": 0, "max": 1},
    "worship_access": {"kind": "dict_enum", "values": ("many", "some", "one", "none")},
    "religious_restrictions": {"kind": "enum", "values": ("none", "some", "high")},
    "languages": {"kind": "languages"},
    "healthcare_index": {"kind": "number", "min": 0, "max": 10},
    "schools_index": {"kind": "number", "min": 0, "max": 10},
    "utilities_index": {"kind": "number", "min": 0, "max": 10},
    "transport_index": {"kind": "number", "min": 0, "max": 10},
    "climate": {"kind": "list_enum", "values": ("cold", "mild", "warm_hot")},
    "coast": {"kind": "bool"},
    "mountains": {"kind": "bool"},
    "forests": {"kind": "bool"},
    "foreign_property": {"kind": "enum", "values": ("free", "restricted", "no")},
    "business_without_partner": {"kind": "bool"},
    "residence_routes": {"kind": "routes"},
}
