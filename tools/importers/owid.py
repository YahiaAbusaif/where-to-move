"""Import Our World in Data charts (CC BY 4.0) as importer-owned facts."""

import csv
import io
import urllib.request

from tools import common
from tools.importers.worldbank import USER_AGENT

URL = ("https://ourworldindata.org/grapher/{slug}.csv"
       "?v=1&csvType=full&useColumnShortNames=true")

CHARTS = {
    "homicide_rate": "homicide-rate-unodc",
    "cpi": "ti-corruption-perception-index",
    "equal_law_index": "individual-liberties-and-equality-before-the-law-index",
}

TEMPERATURE_SLUG = "average-monthly-surface-temperature"

RELIGION_SLUG = "share-of-population-by-religious-affiliation"
RELIGION_CHART = "https://ourworldindata.org/grapher/" + RELIGION_SLUG
RELIGION_COLUMNS = {
    "christian": "share__religion_christians",
    "jewish": "share__religion_jews",
    "muslim": "share__religion_muslims",
    "hindu": "share__religion_hindus",
    "buddhist": "share__religion_buddhists",
    "other": "share__religion_other_religions",
    "none": "share__religion_religiously_unaffiliated",
}
SHARE_TOTAL_RANGE = (0.95, 1.05)

# Charts that also carry states that no longer exist (the Papal States under VAT):
# a series that ends more than this many years before the newest one is left out.
CURRENT_WITHIN = {"equal_law_index": 5}


def parse_owid_csv(text):
    """code -> {year: value}. Raises ValueError unless the text is a CSV with
    entity, code, year headers and at least one data row."""
    text = text.lstrip("\ufeff")
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        raise ValueError("OWID response is empty")
    header = [h.strip().lower() for h in rows[0]]
    try:
        code_i, year_i = header.index("code"), header.index("year")
        header.index("entity")
    except ValueError:
        raise ValueError(f"OWID response is not the expected CSV: {text[:80]!r}")
    # The value is the last column, not counting a trailing owid_region.
    value_i = len(header) - 1
    while value_i >= 0 and header[value_i] == "owid_region":
        value_i -= 1
    if value_i in (code_i, year_i) or value_i < 3 or "entity" == header[value_i]:
        raise ValueError("OWID CSV has no value column")
    out = {}
    seen = 0
    for row in rows[1:]:
        if len(row) < len(header):
            continue
        seen += 1
        code = row[code_i].strip()
        if not code:
            continue
        if code.startswith("OWID_") and code not in common.ISO3_ALIASES:
            continue
        try:
            year = int(row[year_i])
            value = float(row[value_i])
        except ValueError:
            continue
        out.setdefault(code, {})[year] = value
    if not seen:
        raise ValueError("OWID CSV has no data rows")
    return out


def parse_religion_csv(text):
    """code -> {year: {faith: percent}}, without the rows that hold no number.
    Raises ValueError unless the text has the expected columns and data rows."""
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    header = reader.fieldnames or []
    missing = [c for c in ("entity", "code", "year", *RELIGION_COLUMNS.values())
               if c not in header]
    if missing:
        raise ValueError(f"OWID religion CSV lacks {', '.join(missing)}: {text[:80]!r}")
    out = {}
    seen = 0
    for row in reader:
        seen += 1
        code = (row["code"] or "").strip()
        if not code or (code.startswith("OWID_") and code not in common.ISO3_ALIASES):
            continue
        shares = {faith: float(row[column]) for faith, column in RELIGION_COLUMNS.items()
                  if (row[column] or "").strip()}
        if shares:
            out.setdefault(code, {})[int(row["year"])] = shares
    if not seen:
        raise ValueError("OWID religion CSV has no data rows")
    return out


def build_religion_facts(by_code, index, run_month):
    """A batch from each country's latest year, and the (iso2, year, total)
    rows left out because their shares do not add up to about 1."""
    countries, rejected = {}, []
    low, high = SHARE_TOTAL_RANGE
    for code, series in by_code.items():
        iso2 = index.get(code)
        if iso2 is None:
            continue
        year = max(series)
        total = sum(series[year].values()) / 100
        if not low <= total <= high:
            rejected.append((iso2, year, round(total, 3)))
            continue
        rounded = {faith: round(v / 100, 2) for faith, v in series[year].items()}
        countries[iso2] = {"facts": {"religion_shares": {
            "value": {faith: v for faith, v in rounded.items() if v >= 0.01},
            "date": run_month, "tier": "B", "data_year": year,
            "source": f"Pew Research Center (2025), via Our World in Data, "
                      f"data year {year}, {RELIGION_CHART}"}}}
    return {"countries": countries}, rejected


def parse_monthly_csv(text):
    """code -> {(year, month): degrees}. Raises ValueError unless the text has
    the expected columns and data rows."""
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    header = reader.fieldnames or []
    missing = [c for c in ("entity", "code", "month", "temperature_2m") if c not in header]
    if missing:
        raise ValueError(f"OWID monthly CSV lacks {', '.join(missing)}: {text[:80]!r}")
    out = {}
    seen = 0
    for row in reader:
        seen += 1
        code = (row["code"] or "").strip()
        if not code or (code.startswith("OWID_") and code not in common.ISO3_ALIASES):
            continue
        try:
            year, month = (int(part) for part in row["month"].split("-"))
            value = float(row["temperature_2m"])
        except (TypeError, ValueError):
            continue
        out.setdefault(code, {})[year, month] = value
    if not seen:
        raise ValueError("OWID monthly CSV has no data rows")
    return out


def _complete_years(series, years):
    """The last `years` years that have all 12 months, or [] when there are fewer."""
    months = {}
    for year, month in series:
        months.setdefault(year, set()).add(month)
    full = sorted(year for year, got in months.items() if len(got) == 12)
    return full[-years:] if len(full) >= years else []


def month_extremes(series, years=10):
    """(coldest, hottest) calendar month, each the mean over the last complete
    years, or None when the series has too few of them."""
    used = _complete_years(series, years)
    if not used:
        return None
    means = [sum(series[year, month] for year in used) / len(used) for month in range(1, 13)]
    return min(means), max(means)


def build_temperature_facts(series_by_code, index, run_month, years=10):
    countries = {}
    for code, series in series_by_code.items():
        iso2 = index.get(code)
        got = month_extremes(series, years)
        if iso2 is None or got is None:
            continue
        used = _complete_years(series, years)
        source = ("Copernicus Climate Change Service ERA5 via Our World in Data (CC BY 4.0), "
                  f"national average of each month, mean of {used[0]} to {used[-1]}. "
                  "Contains modified Copernicus Climate Change Service information, "
                  f"https://ourworldindata.org/grapher/{TEMPERATURE_SLUG}")
        countries[iso2] = {"facts": {
            key: {"value": round(value, 1), "date": run_month, "source": source,
                  "tier": "A", "data_year": used[-1]}
            for key, value in zip(("coldest_month_c", "hottest_month_c"), got)}}
    return {"countries": countries}


def _homicide(value, year):
    return (round(value, 2),
            f"UNODC via Our World in Data, data year {year}", "A")


def _cpi(value, year):
    return (int(round(value)),
            f"Transparency International CPI {year} (CC BY-ND 4.0) "
            "via Our World in Data", "A")


def _equal_law(value, year):
    return (round(value, 3),
            "V-Dem (2026) individual liberties and equality before the law index "
            f"(CC BY 4.0) via Our World in Data, data year {year}, "
            f"https://ourworldindata.org/grapher/{CHARTS['equal_law_index']}", "B")


BUILDERS = {"homicide_rate": _homicide, "cpi": _cpi, "equal_law_index": _equal_law}


def build_owid_facts(series_by_key, index, run_month):
    countries = {}
    for key, by_code in series_by_key.items():
        build = BUILDERS[key]
        newest = max((max(s) for s in by_code.values() if s), default=0)
        for code, series in by_code.items():
            iso2 = index.get(code)
            if iso2 is None or not series:
                continue
            year = max(series)
            if newest - year > CURRENT_WITHIN.get(key, newest):
                continue
            value, source, tier = build(series[year], year)
            countries.setdefault(iso2, {"facts": {}})["facts"][key] = {
                "value": value, "date": run_month, "source": source,
                "tier": tier, "data_year": year}
    return {"countries": countries}


def fetch_csv(slug):
    req = urllib.request.Request(URL.format(slug=slug),
                                 headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read().decode("utf-8-sig")


def main():
    import datetime
    doc, languages = common.load_data(common.DATA_DIR)
    index = common.iso3_index(doc["countries"])
    series = {key: parse_owid_csv(fetch_csv(slug)) for key, slug in CHARTS.items()}
    religion = parse_religion_csv(fetch_csv(RELIGION_SLUG))
    temperatures = parse_monthly_csv(fetch_csv(TEMPERATURE_SLUG))
    month = datetime.date.today().strftime("%Y-%m")
    batch = build_owid_facts(series, index, month)
    religion_batch, rejected = build_religion_facts(religion, index, month)
    for extra in (religion_batch, build_temperature_facts(temperatures, index, month)):
        for code, entry in extra["countries"].items():
            batch["countries"].setdefault(code, {"facts": {}})["facts"].update(entry["facts"])
    for code, year, total in rejected:
        print(f"{code}: religion_shares {year} not written, shares add up to {total}")
    new_doc, new_langs, problems = common.merge(doc, languages, batch, "import")
    print(f"{len(problems)} problems")
    if problems:
        print("\n".join(problems))
        return 1
    common.write_data(common.DATA_DIR, new_doc, new_langs)
    counts, years = {}, {}
    for entry in batch["countries"].values():
        for key, fact in entry["facts"].items():
            counts[key] = counts.get(key, 0) + 1
            years.setdefault(key, {}).setdefault(fact["data_year"], 0)
            years[key][fact["data_year"]] += 1
    for key in sorted(counts):
        print(f"{key}: {counts[key]}, data years {dict(sorted(years[key].items()))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
