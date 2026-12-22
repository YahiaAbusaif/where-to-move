"""Import OECD Global Revenue Statistics (CC BY 4.0) as importer-owned facts.

Dataflow OECD.CTP.TPS DSD_REV_COMP_GLOBAL@DF_RSGLOBAL (Global Revenue
Statistics, comparative tax revenues), found on data-explorer.oecd.org.
Key: all areas, TAX_REV, general government (S13), total tax revenue
including social contributions (_T), % of GDP (PT_B1GQ), annual.
"""

import csv
import io
import urllib.request

from tools import common
from tools.importers.worldbank import USER_AGENT

QUERY_URL = ("https://sdmx.oecd.org/public/rest/data/"
             "OECD.CTP.TPS,DSD_REV_COMP_GLOBAL@DF_RSGLOBAL,2.1/"
             "..S13._T._T.PT_B1GQ.A?startPeriod=2015&format=csvfile")

SOURCE = ("OECD Global Revenue Statistics, total tax revenue including "
          "social contributions, % of GDP, data year {year}")


def parse_sdmx_csv(text):
    """area code -> {year: value}. Raises ValueError unless the text is an
    SDMX CSV with REF_AREA, TIME_PERIOD, OBS_VALUE and at least one row."""
    text = text.lstrip("\ufeff")
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        raise ValueError("OECD response is empty")
    header = [h.strip() for h in rows[0]]
    try:
        area_i = header.index("REF_AREA")
        year_i = header.index("TIME_PERIOD")
        value_i = header.index("OBS_VALUE")
    except ValueError:
        raise ValueError(f"OECD response is not the expected CSV: {text[:80]!r}")
    need = max(area_i, year_i, value_i) + 1
    out, seen = {}, 0
    for row in rows[1:]:
        if len(row) < need:
            continue
        seen += 1
        area = row[area_i].strip()
        if not area:
            continue
        try:
            year = int(row[year_i])
            value = float(row[value_i])
        except ValueError:
            continue
        if not value > 0:  # OECD reports 0 for "not yet available"
            continue
        out.setdefault(area, {})[year] = value
    if not seen:
        raise ValueError("OECD CSV has no data rows")
    return out


def build_tax_facts(series, index, run_month):
    countries = {}
    for code, by_year in series.items():
        iso2 = index.get(code)  # aggregates (OECD, LAC, ...) are not in the index
        if iso2 is None or not by_year:
            continue
        year = max(by_year)
        countries.setdefault(iso2, {"facts": {}})["facts"]["tax_revenue_pct_gdp"] = {
            "value": round(by_year[year], 1), "date": run_month,
            "source": SOURCE.format(year=year), "tier": "A", "data_year": year}
    return {"countries": countries}


def fetch_csv(url=QUERY_URL):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=300) as resp:
        return resp.read().decode("utf-8-sig")


def main():
    import datetime
    doc, languages = common.load_data(common.DATA_DIR)
    index = common.iso3_index(doc["countries"])
    series = parse_sdmx_csv(fetch_csv())
    batch = build_tax_facts(series, index, datetime.date.today().strftime("%Y-%m"))
    before = {c: v.get("facts", {}).get("tax_revenue_pct_gdp")
              for c, v in doc["countries"].items()}
    new_doc, new_langs, problems = common.merge(doc, languages, batch, "import")
    print(f"{len(problems)} problems")
    if problems:
        print("\n".join(problems))
        return 1
    common.write_data(common.DATA_DIR, new_doc, new_langs)
    years = {}
    replaced = 0
    for code, entry in batch["countries"].items():
        fact = entry["facts"]["tax_revenue_pct_gdp"]
        years[fact["data_year"]] = years.get(fact["data_year"], 0) + 1
        old = before.get(code)
        if old and "World Bank" in old.get("source", ""):
            replaced += 1
    print(f"tax_revenue_pct_gdp: {len(batch['countries'])} written, "
          f"{replaced} replaced a World Bank value, "
          f"data years {dict(sorted(years.items()))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
