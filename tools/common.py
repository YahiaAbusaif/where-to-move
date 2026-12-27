"""Shared helpers for the maintainer tools."""

import copy
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "skills" / "where-to-move" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from wtm import data  # noqa: E402
from wtm.constants import FACT_SPECS, STUDY_SPECS  # noqa: E402

DATA_DIR = REPO / "skills" / "where-to-move" / "data"
BATCHES_PATH = pathlib.Path(__file__).resolve().parent / "batches.json"

IMPORTED_KEYS = frozenset({
    "cpi", "homicide_rate", "inflation_pct", "unemployment_pct",
    "currency_change_5y_pct", "political_stability_pct", "wgi_rule_of_law",
    "tax_revenue_pct_gdp", "import_tariff_pct", "cost_single_usd", "healthcare_index",
    "schools_index", "utilities_index", "forests", "religion_shares",
    "voice_score", "out_of_pocket_pct", "housing_level", "price_levels", "equal_law_index",
    "coldest_month_c", "hottest_month_c",
})
RESEARCHED_KEYS = frozenset(FACT_SPECS) - IMPORTED_KEYS
# Researched keys the citizenship law importer also fills.
LAW_KEYS = frozenset({"citizenship_by_birth", "children_follow", "spouse_follows"})

ISO3_ALIASES = {"XKX": "XK", "KSV": "XK", "OWID_KOS": "XK"}


def iso3_index(countries):
    index = {c["iso3"]: code for code, c in countries.items() if c.get("iso3")}
    for alias, code in ISO3_ALIASES.items():
        if code in countries:
            index[alias] = code
    return index


def load_data(data_dir):
    data_dir = pathlib.Path(data_dir)
    doc = data.load_json(data_dir / "countries.json")
    languages = data.load_json(data_dir / "languages.json")
    return doc, languages


def load_study(data_dir):
    """(study.json, scholarships.json, universities.json, country-groups.json), empty where there is none."""
    folder = pathlib.Path(data_dir)
    return [data.load_json(folder / f"{name}.json") if (folder / f"{name}.json").is_file() else empty
            for name, empty in (("study", {}), ("scholarships", []), ("universities", {}), ("country-groups", {}))]


def write_study(data_dir, name, content):
    """study.json by country code with the facts in the order of STUDY_SPECS, or scholarships.json as it comes."""
    if name == "study":
        content = {"countries": {code: {"facts": {k: country["facts"][k] for k in STUDY_SPECS if k in country["facts"]}}
                                 for code, country in sorted(content["countries"].items())}}
    data.write_text(pathlib.Path(data_dir) / f"{name}.json", _dump(content))


def _dump(obj):
    return json.dumps(obj, ensure_ascii=False, indent=1) + "\n"


def _sorted_doc(doc):
    out = dict(doc)
    countries = {}
    for code in sorted(doc["countries"]):
        country = dict(doc["countries"][code])
        if "facts" in country:
            country["facts"] = {k: country["facts"][k] for k in sorted(country["facts"])}
        countries[code] = country
    out["countries"] = countries
    return out


def write_data(data_dir, doc, languages):
    data_dir = pathlib.Path(data_dir)
    data.write_text(data_dir / "countries.json", _dump(_sorted_doc(doc)))
    data.write_text(data_dir / "languages.json", _dump({k: languages[k] for k in sorted(languages)}))


def merge(doc, languages, batch, owner):
    new_doc = copy.deepcopy(doc)
    new_langs = copy.deepcopy(languages)
    problems = []
    countries = new_doc["countries"]
    for code, entry in (batch.get("countries") or {}).items():
        if code not in countries:
            problems.append(f"{code}: unknown country code")
            continue
        for key, record in (entry.get("facts") or {}).items():
            where = f"{code}.{key}"
            if owner == "research":
                if key not in RESEARCHED_KEYS:
                    problems.append(f"{where}: research batches may only carry researched keys")
                    continue
            elif owner == "import":
                if key not in IMPORTED_KEYS:
                    problems.append(f"{where}: importers may only carry imported keys")
                    continue
            elif owner == "supplement":
                if key not in IMPORTED_KEYS:
                    problems.append(f"{where}: supplements may only carry imported keys")
                    continue
                if key in countries[code].get("facts", {}):
                    problems.append(f"{where}: supplement may only fill a missing fact")
                    continue
            elif owner == "law":
                if key not in LAW_KEYS:
                    problems.append(f"{where}: the law importer may only carry law keys")
                    continue
                old = countries[code].get("facts", {}).get(key)
                # A fact with another source was researched: it stays.
                if old is not None and "GLOBALCIT" not in old.get("source", "").upper():
                    continue
            else:
                raise ValueError(f"unknown owner {owner}")
            countries[code].setdefault("facts", {})[key] = record
    for code, lang in (batch.get("languages") or {}).items():
        new_langs[code] = lang
    problems.extend(data.validate(countries, new_langs))
    if problems:
        return doc, languages, problems
    return new_doc, new_langs, []


def drop_facts(doc, key, source_contains):
    changed = []
    for code, country in doc["countries"].items():
        record = country.get("facts", {}).get(key)
        if record is not None and source_contains in str(record.get("source", "")):
            del country["facts"][key]
            changed.append(code)
    return changed
