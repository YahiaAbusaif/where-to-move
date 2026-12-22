"""Import World Bank indicators (CC BY 4.0) as importer-owned facts."""

import json
import urllib.request

from tools import common

URL = ("https://api.worldbank.org/v2/country/all/indicator/{code}"
       "?format=json&per_page=1000&date=2010:2026")
USER_AGENT = "where-to-move-data-tools"
US_REFERENCE_USD = 2500
WGI_PV = "GOV_WGI_PV.SC"
WGI_RL = "GOV_WGI_RL.SC"

SOURCES = {"SH_UHC_SCI": 2}
INDICATORS = [
    "FP.CPI.TOTL.ZG", "SL.UEM.TOTL.ZS", "PA.NUS.FCRF", "PA.NUS.PRVT.PP",
    "SH_UHC_SCI", "HD.HCI.HLOS", "EG.ELC.ACCS.ZS", "SH.H2O.SMDW.ZS",
    "IT.NET.USER.ZS", "AG.LND.FRST.ZS", "GC.TAX.TOTL.GD.ZS", WGI_PV, WGI_RL,
]


def parse_wb(payload):
    out = {}
    for row in payload[1] or []:
        iso3 = row.get("countryiso3code")
        value = row.get("value")
        if not iso3 or value is None:
            continue
        try:
            year = int(row["date"])
        except (KeyError, TypeError, ValueError):
            continue
        out.setdefault(iso3, {})[year] = value
    return out


def latest(series):
    if not series:
        return None
    year = max(series)
    return year, series[year]


def decode_wb(body):
    try:
        payload = json.loads(body.decode("utf-8-sig"))
    except (ValueError, UnicodeDecodeError):
        payload = None
    if not isinstance(payload, list):
        head = body[:80].decode("utf-8", errors="replace")
        raise RuntimeError(f"World Bank API did not return data: {head}")
    return payload


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=300) as resp:
        return decode_wb(resp.read())


def fetch_pages(url, get=None):
    get = get or _get
    payload = get(url)
    pages = int(payload[0].get("pages", 1)) if payload and isinstance(payload[0], dict) else 1
    rows = list(payload[1] or []) if len(payload) > 1 else []
    for page in range(2, pages + 1):
        more = get(url + f"&page={page}")
        rows.extend(more[1] or [] if len(more) > 1 else [])
    return [payload[0], rows]


CHUNK = 40
MIN_COST_USD = 100


def fetch_indicator(code, source=None, countries=None):
    """All countries in one request, or (countries given) in chunks of CHUNK
    codes, for indicators whose all-country request times out."""
    url = URL.format(code=code)
    if source is not None:
        url += f"&source={source}"
    if not countries:
        return fetch_pages(url)
    rows = []
    meta = None
    codes = sorted(countries)
    for i in range(0, len(codes), CHUNK):
        part = ";".join(codes[i:i + CHUNK])
        got = fetch_pages(url.replace("/country/all/", f"/country/{part}/"))
        meta = meta or got[0]
        rows.extend(got[1])
    return [meta, rows]


def _source(indicator, year, extra=""):
    text = (f"World Bank {indicator}, data year {year}, "
            f"https://data.worldbank.org/indicator/{indicator}")
    return text + (", " + extra if extra else "")


def _fact(value, year, source, tier, run_month):
    return {"value": value, "date": run_month, "source": source, "tier": tier,
            "data_year": year}


def _clamp(x, lo, hi):
    return max(lo, min(hi, x))


def _country_facts(get, run_month):
    """get(indicator) -> {year: value} for one country."""
    facts = {}

    def simple(key, ind, convert, extra="", valid=None):
        series = get(ind)
        if valid:
            series = {y: v for y, v in series.items() if valid(v)}
        got = latest(series)
        if got:
            year, v = got
            facts[key] = _fact(convert(v), year, _source(ind, year, extra), "A", run_month)

    simple("inflation_pct", "FP.CPI.TOTL.ZG", lambda v: round(v, 1))
    simple("unemployment_pct", "SL.UEM.TOTL.ZS", lambda v: round(v, 1))
    simple("healthcare_index", "SH_UHC_SCI", lambda v: round(v / 10, 1))
    simple("schools_index", "HD.HCI.HLOS",
           lambda v: round(_clamp((v - 300) / 30, 0, 10), 1))
    simple("forests", "AG.LND.FRST.ZS", lambda v: v >= 25)
    simple("tax_revenue_pct_gdp", "GC.TAX.TOTL.GD.ZS", lambda v: round(v, 1),
           "central government taxes only, excludes social contributions",
           valid=lambda v: 0 <= v <= 100)
    simple("political_stability_pct", WGI_PV, lambda v: round(v, 1))
    simple("wgi_rule_of_law", WGI_RL, lambda v: round(v, 1))

    fx = get("PA.NUS.FCRF")
    if fx:
        for year in sorted(fx, reverse=True):
            if year - 5 in fx and fx[year]:
                change = round((fx[year - 5] / fx[year] - 1) * 100, 1)
                facts["currency_change_5y_pct"] = _fact(
                    change, year, _source("PA.NUS.FCRF", year), "A", run_month)
                break
        ppp = get("PA.NUS.PRVT.PP")
        both = [y for y in fx if y in ppp and fx[y]]
        if both:
            year = max(both)
            cost = round(US_REFERENCE_USD * ppp[year] / fx[year])
            source = (f"Model: {US_REFERENCE_USD:,} USD US reference (one person, "
                      "mid-sized city, 1-bedroom rent outside the centre plus living costs) "
                      "× World Bank private consumption price level "
                      f"(PA.NUS.PRVT.PP / PA.NUS.FCRF), data year {year}")
            if cost >= MIN_COST_USD and year >= int(run_month[:4]) - 5:
                facts["cost_single_usd"] = _fact(cost, year, source, "C", run_month)

    parts = []
    for ind in ("EG.ELC.ACCS.ZS", "SH.H2O.SMDW.ZS", "IT.NET.USER.ZS"):
        got = latest(get(ind))
        if got:
            parts.append((ind, got[0], got[1]))
    if len(parts) >= 2:
        mean = sum(p[2] for p in parts) / len(parts)
        year = min(p[1] for p in parts)
        names = ", ".join(p[0] for p in parts)
        source = (f"World Bank {names}, data year {year}, "
                  "https://data.worldbank.org/indicator/" + parts[0][0])
        facts["utilities_index"] = _fact(round(mean / 10, 1), year, source, "A", run_month)
    return facts


def build_wb_facts(series_by_indicator, index, run_month):
    codes = set()
    for series in series_by_indicator.values():
        codes.update(series)
    countries = {}
    for iso3 in sorted(codes):
        iso2 = index.get(iso3)
        if iso2 is None:
            continue
        facts = _country_facts(
            lambda ind, iso3=iso3: series_by_indicator.get(ind, {}).get(iso3, {}), run_month)
        if facts:
            countries[iso2] = {"facts": facts}
    return {"countries": countries}


def main():
    import datetime
    doc, languages = common.load_data(common.DATA_DIR)
    index = common.iso3_index(doc["countries"])
    series = {code: parse_wb(fetch_indicator(code, SOURCES.get(code), index if code in SOURCES else None)) for code in INDICATORS}
    batch = build_wb_facts(series, index, datetime.date.today().strftime("%Y-%m"))
    new_doc, new_langs, problems = common.merge(doc, languages, batch, "import")
    if problems:
        print("\n".join(problems))
        return 1
    common.write_data(common.DATA_DIR, new_doc, new_langs)
    counts = {}
    for entry in batch["countries"].values():
        for key in entry["facts"]:
            counts[key] = counts.get(key, 0) + 1
    for key in sorted(counts):
        print(f"{key}: {counts[key]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
