"""Load and validate the cached country data."""

import json
import math
import re

from .constants import COST_LIKE, FACT_SPECS, ROUTE_TYPES, TIERS

DATE_RE = re.compile(r"^\d{4}-\d{2}$")
ISO3_RE = re.compile(r"^[A-Z]{3}$")
LANGUAGE_FIELDS = ("name", "family", "branch", "script")
AGREEMENT_FIELDS = ("name", "from", "to", "conditions", "source", "tier", "date")
ROUTE_NUMBERS = ("min_income_usd_month", "min_funds_usd", "min_investment_usd", "min_age")


def load_json(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def load_countries(path):
    return load_json(path)["countries"]


def with_neighbour_costs(countries):
    """The countries, where one without a living cost has the prices of its neighbour and says so in `cost_like`."""
    out = dict(countries)
    for code, like in COST_LIKE.items():
        there = countries.get(like)
        if code not in countries or there is None or has_fact(countries[code], "cost_single_usd"):
            continue
        if not has_fact(there, "cost_single_usd"):
            continue
        prices = {key: dict(there["facts"][key], tier="C",
                            source=f"Estimate, the figure of {there['name']}: {there['facts'][key]['source']}")
                  for key in ("cost_single_usd", "housing_level", "price_levels") if has_fact(there, key)}
        out[code] = dict(countries[code], cost_like=like, facts={**countries[code]["facts"], **prices})
    return out


def load_languages(path):
    return load_json(path)


def load_free_movement(path):
    return load_json(path)


def percentile(values, p):
    """The value p percent of the way up the sorted list, by nearest rank."""
    ordered = sorted(values)
    return ordered[max(math.ceil(p / 100 * len(ordered)) - 1, 0)]


def band_points(value, bands):
    """10, 7.5, 5 or 2.5 for the first of four falling limits the value reaches, else 0."""
    return next((points for points, floor in zip((10, 7.5, 5, 2.5), bands) if value >= floor), 0.0)


def fact(country, key):
    record = country.get("facts", {}).get(key)
    return None if record is None else record.get("value")


def has_fact(country, key):
    return key in country.get("facts", {})


def fact_date(country, key):
    record = country.get("facts", {}).get(key)
    return None if record is None else record.get("date")


def months_between(yyyy_mm, today):
    year, month = (int(x) for x in yyyy_mm.split("-"))
    return (today.year * 12 + today.month) - (year * 12 + month)


def stale_facts(countries, today, months=18):
    out = []
    for code, country in countries.items():
        for key, record in country.get("facts", {}).items():
            date = record.get("date", "")
            if DATE_RE.match(date) and months_between(date, today) > months:
                out.append((code, key, date))
    return out


def old_facts(countries, today, years=5):
    out = []
    for code, country in countries.items():
        for key, record in country.get("facts", {}).items():
            year = record.get("data_year")
            if isinstance(year, int) and not isinstance(year, bool) and today.year - year > years:
                out.append((code, key, year))
    return out


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _check_range(where, value, spec, problems):
    if "min" in spec and value < spec["min"]:
        problems.append(f"{where}: {value} is below {spec['min']}")
    if "max" in spec and value > spec["max"]:
        problems.append(f"{where}: {value} is above {spec['max']}")


def _check_value(where, value, spec, languages, problems):
    kind = spec["kind"]
    if value is None:
        if not spec.get("nullable"):
            problems.append(f"{where}: value is null")
        return
    if kind == "bool":
        if not isinstance(value, bool):
            problems.append(f"{where}: expected true or false")
    elif kind == "int":
        if not isinstance(value, int) or isinstance(value, bool):
            problems.append(f"{where}: expected a whole number")
        else:
            _check_range(where, value, spec, problems)
    elif kind == "number":
        if not _is_number(value):
            problems.append(f"{where}: expected a number")
        else:
            _check_range(where, value, spec, problems)
    elif kind == "enum":
        if value not in spec["values"]:
            problems.append(f"{where}: '{value}' is not one of {', '.join(spec['values'])}")
    elif kind == "list_enum":
        if not isinstance(value, list) or not value:
            problems.append(f"{where}: expected a non-empty list")
        else:
            for v in value:
                if v not in spec["values"]:
                    problems.append(f"{where}: '{v}' is not one of {', '.join(spec['values'])}")
    elif kind == "dict_number":
        if not isinstance(value, dict):
            problems.append(f"{where}: expected an object")
        elif "keys" in spec and set(value) != set(spec["keys"]):
            problems.append(f"{where}: expected exactly {', '.join(spec['keys'])}")
        elif "some_of" in spec and not (value and set(value) <= set(spec["some_of"])):
            problems.append(f"{where}: expected one or more of {', '.join(spec['some_of'])}")
        else:
            for k, v in value.items():
                if not _is_number(v):
                    problems.append(f"{where}.{k}: expected a number")
                else:
                    _check_range(f"{where}.{k}", v, spec, problems)
    elif kind == "dict_enum":
        if not isinstance(value, dict):
            problems.append(f"{where}: expected an object")
        elif "keys" in spec and set(value) != set(spec["keys"]):
            problems.append(f"{where}: expected exactly {' and '.join(spec['keys'])}")
        else:
            for k, v in value.items():
                if v not in spec["values"]:
                    problems.append(f"{where}.{k}: '{v}' is not one of {', '.join(spec['values'])}")
    elif kind == "languages":
        if not isinstance(value, list):
            problems.append(f"{where}: expected a list")
            return
        for item in value:
            code = item.get("code") if isinstance(item, dict) else None
            if code not in languages:
                problems.append(f"{where}: language code '{code}' is not in languages.json")
            share = item.get("share") if isinstance(item, dict) else None
            if not _is_number(share) or not 0 <= share <= 1:
                problems.append(f"{where}: share for '{code}' must be between 0 and 1")
            if not isinstance(item, dict) or not isinstance(item.get("official"), bool):
                problems.append(f"{where}: official for '{code}' must be true or false")
    elif kind == "routes":
        if not isinstance(value, list):
            problems.append(f"{where}: expected a list")
            return
        for i, route in enumerate(value):
            rw = f"{where}[{i}]"
            if not isinstance(route, dict) or route.get("type") not in ROUTE_TYPES:
                problems.append(f"{rw}: type must be one of {', '.join(ROUTE_TYPES)}")
                continue
            for k in ROUTE_NUMBERS:
                v = route.get(k)
                if v is not None and not _is_number(v):
                    problems.append(f"{rw}.{k}: expected a number or null")
            months = route.get("max_months")
            if months is not None and (isinstance(months, bool) or not isinstance(months, int) or months < 1):
                problems.append(f"{rw}.max_months: expected a whole number above 0")
            if not isinstance(route.get("leads_to_pr"), bool):
                problems.append(f"{rw}.leads_to_pr: expected true or false")
            if not isinstance(route.get("excluded_nationalities", []), list):
                problems.append(f"{rw}.excluded_nationalities: expected a list")


def check_record(where, record, problems):
    """Whether a fact record has a value to look at. What is wrong around the value goes into problems."""
    if not isinstance(record, dict):
        problems.append(f"{where}: expected a fact record")
        return False
    for field in ("value", "date", "source", "tier"):
        if field not in record:
            problems.append(f"{where}: missing {field}")
    if "date" in record and not DATE_RE.match(str(record["date"])):
        problems.append(f"{where}: date '{record['date']}' must be YYYY-MM")
    if "data_year" in record:
        year = record["data_year"]
        if not isinstance(year, int) or isinstance(year, bool) or not 1900 <= year <= 2100:
            problems.append(f"{where}: data_year must be a whole year from 1900 to 2100")
    if "tier" in record and record["tier"] not in TIERS:
        problems.append(f"{where}: tier '{record['tier']}' must be A, B or C")
    return "value" in record


def check_facts(code, facts, languages):
    """Problems of the facts of one country, each a record by its key."""
    problems = []
    for key, record in facts.items():
        where = f"{code}.{key}"
        spec = FACT_SPECS.get(key)
        if spec is None:
            problems.append(f"{where}: unknown fact")
        elif check_record(where, record, problems):
            _check_value(where, record["value"], spec, languages, problems)
    return problems


def validate(countries, languages):
    problems = []
    for code, lang in languages.items():
        for field in LANGUAGE_FIELDS:
            if not lang.get(field):
                problems.append(f"languages.json {code}: missing {field}")
    for code, country in countries.items():
        if not isinstance(country.get("name"), str) or not country["name"]:
            problems.append(f"{code}: missing name")
        if "iso3" in country and not (isinstance(country["iso3"], str) and ISO3_RE.fullmatch(country["iso3"])):
            problems.append(f"{code}: iso3 must be three uppercase letters")
        capital = country.get("capital") or {}
        if not (_is_number(capital.get("lat")) and _is_number(capital.get("lon"))):
            problems.append(f"{code}: capital needs numeric lat and lon")
        problems += check_facts(code, country.get("facts", {}), languages)
    return problems


def validate_free_movement(agreements, countries):
    if not isinstance(agreements, list):
        return ["free-movement.json: expected a list"]
    problems = []
    for i, record in enumerate(agreements):
        if not isinstance(record, dict):
            problems.append(f"free-movement.json[{i}]: expected an agreement record")
            continue
        where = f"free-movement.json {record.get('name') or i}"
        for field in AGREEMENT_FIELDS:
            if field not in record:
                problems.append(f"{where}: missing {field}")
        for field in ("name", "conditions", "source"):
            if field in record and not (isinstance(record[field], str) and record[field]):
                problems.append(f"{where}: {field} must be text")
        for field in ("from", "to"):
            if field not in record:
                continue
            codes = record[field]
            if not isinstance(codes, list) or not codes:
                problems.append(f"{where}: {field} must be a non-empty list of country codes")
                continue
            for code in codes:
                if not isinstance(code, str) or code not in countries:
                    problems.append(f"{where}: {field} has unknown country code {code!r}")
        if "date" in record and not DATE_RE.match(str(record["date"])):
            problems.append(f"{where}: date '{record['date']}' must be YYYY-MM")
        if "tier" in record and record["tier"] not in TIERS:
            problems.append(f"{where}: tier '{record['tier']}' must be A, B or C")
    return problems
