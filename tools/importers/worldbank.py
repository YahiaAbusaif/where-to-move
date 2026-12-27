"""Import World Bank indicators (CC BY 4.0) as importer-owned facts."""

import json
import urllib.request

from tools import common

URL = ("https://api.worldbank.org/v2/country/all/indicator/{code}"
       "?format=json&per_page=1000&date=2010:2026")
COUNTRY_URL = "https://api.worldbank.org/v2/country?format=json&per_page=400"
USER_AGENT = "where-to-move-data-tools"
US_REFERENCE_USD = 2500
WGI_PV = "GOV_WGI_PV.SC"
WGI_RL = "GOV_WGI_RL.SC"
WGI_VA = "GOV_WGI_VA.SC"
TARIFF = "TM.TAX.MRCH.WM.AR.ZS"
OUT_OF_POCKET = "SH.XPD.OOPC.CH.ZS"
# ICP 2021 price level indexes (World = 100). They exist for 2021 only.
ICP_SERIES_URL = ("https://api.worldbank.org/v2/sources/90/country/all/series/{series}/"
                  "classification/PX.WL/time/YR2021/data?format=json&per_page=5000")
# Actual housing, water, electricity, gas and other fuels.
ICP_HOUSING = "9060000"
ICP_URL = ICP_SERIES_URL.format(series=ICP_HOUSING)
# The parts of the price_levels fact: food and non-alcoholic drinks, restaurants and hotels, transport.
ICP_PARTS = {"food": "1101000", "eating_out": "1111000", "transport": "1107000"}
ICP_YEAR = 2021
# GDP per head in dollars and in PPP dollars: their ratio is a price level that
# does not depend on the local currency unit.
GDP_USD = "NY.GDP.PCAP.CD"
GDP_PPP = "NY.GDP.PCAP.PP.CD"
# Consumer price level over GDP price level, outside which the consumer one is wrong.
PRICE_RATIO_RANGE = (0.6, 1.8)

# Changes of currency: first year of the PA.NUS.FCRF series in the new currency,
# and old units per new unit.
REDENOMINATIONS = {
    "HRV": (2023, 7.5345),     # kuna to euro
    "ZWE": (2025, 2498.7242),  # Zimbabwe dollar (ZWL) to ZiG
    "BGR": (2026, 1.95583),    # lev to euro
}
MAX_GAIN_PCT = 50

SOURCES = {"SH_UHC_SCI": 2}
INDICATORS = [
    "FP.CPI.TOTL.ZG", "SL.UEM.TOTL.ZS", "PA.NUS.FCRF", "PA.NUS.PRVT.PP",
    "SH_UHC_SCI", "HD.HCI.HLOS", "EG.ELC.ACCS.ZS", "SH.H2O.SMDW.ZS",
    "IT.NET.USER.ZS", "AG.LND.FRST.ZS", "GC.TAX.TOTL.GD.ZS", TARIFF, WGI_PV, WGI_RL,
    GDP_USD, GDP_PPP, WGI_VA, OUT_OF_POCKET,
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


def _read(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=300) as resp:
        return resp.read()


def _get(url):
    return decode_wb(_read(url))


def parse_icp(payload):
    """iso3 -> 2021 price level. Raises RuntimeError unless the reply is one
    page of ICP rows that holds the United States."""
    try:
        rows = payload["source"]["data"]
        if int(payload.get("pages", 1)) > 1:
            raise RuntimeError(f"World Bank ICP reply has more than one page ({ICP_URL})")
        out = {}
        for row in rows:
            ids = {v["concept"]: v["id"] for v in row["variable"]}
            if ids["Time"] == f"YR{ICP_YEAR}" and row["value"] is not None:
                out[ids["Country"]] = row["value"]
    except (KeyError, TypeError):
        raise RuntimeError(f"World Bank API did not return ICP data ({ICP_URL})")
    if not out.get("USA"):
        raise RuntimeError(f"World Bank ICP reply has no United States value ({ICP_URL})")
    return out


def fetch_icp(series=ICP_HOUSING):
    body = _read(ICP_SERIES_URL.format(series=series))
    try:
        payload = json.loads(body.decode("utf-8-sig"))
    except (ValueError, UnicodeDecodeError):
        head = body[:80].decode("utf-8", errors="replace")
        raise RuntimeError(f"World Bank API did not return data: {head}")
    return parse_icp(payload)


def _checked(payload, url):
    """The World Bank reports errors as data: never read one as zero rows."""
    if payload and isinstance(payload[0], dict) and "message" in payload[0]:
        text = "; ".join(str(m.get("value") or m.get("key")) for m in payload[0]["message"])
        raise RuntimeError(f"World Bank API error: {text} ({url})")
    return payload


def _page(payload, url):
    """A page is [metadata, rows]; rows is null when there is no data at all."""
    if len(payload) != 2 or not isinstance(payload[0], dict):
        raise RuntimeError(f"World Bank API returned a malformed page ({url})")
    return payload


def fetch_pages(url, get=None):
    get = get or _get
    payload = _checked(get(url), url)
    meta, first = _page(payload, url)
    rows = list(first or [])
    for page in range(2, int(meta.get("pages", 1)) + 1):
        page_url = url + f"&page={page}"
        more = _page(_checked(get(page_url), page_url), page_url)[1]
        if not more:
            raise RuntimeError(f"World Bank API returned a page without rows ({page_url})")
        rows.extend(more)
    return [meta, rows]


def known_codes(codes):
    """The codes the World Bank knows. One unknown code fails a whole block."""
    known = {row.get("id") for row in fetch_pages(COUNTRY_URL)[1]}
    out = sorted(set(codes) & known)
    if not out:  # no codes would mean the all-country request, which times out
        raise RuntimeError(f"World Bank country list has none of our codes ({COUNTRY_URL})")
    return out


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


def _old_units(fx, first, rate):
    """True when the series itself switches unit at `first`. False when the switch
    is not in it yet, or the World Bank restated the old years in the new unit."""
    before = [y for y in fx if y < first]
    after = [y for y in fx if y >= first]
    if not before or not after or not fx[min(after)]:
        return False
    return fx[max(before)] / fx[min(after)] > rate ** 0.5


def _bad_price_level(ppp, fx, usd, intl, year):
    """True when GDP figures show that the consumer price level of that year is
    wrong, for example a PPP factor and an exchange rate in different currencies."""
    if not (usd.get(year) and intl.get(year)):
        return False
    low, high = PRICE_RATIO_RANGE
    return not low <= ppp[year] / fx[year] / (usd[year] / intl[year]) <= high


def _country_facts(get, run_month, redenomination=None, breaks=None, rent_level=None, part_levels=None):
    """get(indicator) -> {year: value} for one country. A currency gain too large
    to be real is appended to breaks and not written. rent_level is the country's
    2021 housing price level with the United States at 100, or None. part_levels
    holds the same for the parts of price_levels that are known."""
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
    simple("import_tariff_pct", TARIFF, lambda v: round(v, 1),
           "average duty on imported goods, weighted by trade", valid=lambda v: 0 <= v <= 100)
    simple("political_stability_pct", WGI_PV, lambda v: round(v, 1))
    simple("wgi_rule_of_law", WGI_RL, lambda v: round(v, 1))
    simple("voice_score", WGI_VA, lambda v: round(v, 1))
    simple("out_of_pocket_pct", OUT_OF_POCKET, lambda v: round(v, 1))

    fx = get("PA.NUS.FCRF")
    if fx:
        for year in sorted(fx, reverse=True):
            if year - 5 in fx and fx[year]:
                old, new = fx[year - 5], fx[year]
                if redenomination and _old_units(fx, *redenomination):
                    first, rate = redenomination
                    old = old / rate if year - 5 < first else old
                    new = new / rate if year < first else new
                change = round((old / new - 1) * 100, 1)
                if change > MAX_GAIN_PCT:
                    if breaks is not None:
                        breaks.append(change)
                else:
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
            usd, intl = get(GDP_USD), get(GDP_PPP)
            rejected = _bad_price_level(ppp, fx, usd, intl, year)
            if rejected:
                level = usd[year] / intl[year]
                cost = round(US_REFERENCE_USD * level)
                source = (f"Model: {US_REFERENCE_USD:,} USD US reference (one person, "
                          "mid-sized city, 1-bedroom rent outside the centre plus living "
                          "costs) × World Bank GDP price level "
                          f"({GDP_USD} / {GDP_PPP}), data year {year}, used because the "
                          "consumer price level and the exchange rate do not match for "
                          "this country")
            if cost >= MIN_COST_USD and year >= int(run_month[:4]) - 5:
                facts["cost_single_usd"] = _fact(cost, year, source, "C", run_month)
            if (not rejected and year > ICP_YEAR and ppp.get(ICP_YEAR) and fx.get(ICP_YEAR)
                    and not _bad_price_level(ppp, fx, usd, intl, ICP_YEAR)):
                moved = (ppp[year] / fx[year]) / (ppp[ICP_YEAR] / fx[ICP_YEAR])
                if rent_level is not None:
                    facts["housing_level"] = _fact(
                        round(rent_level * moved, 1), ICP_YEAR, _housing_source(year), "C", run_month)
                if part_levels:
                    facts["price_levels"] = _fact(
                        {name: round(level * moved, 1) for name, level in part_levels.items()},
                        ICP_YEAR, _parts_source(year), "C", run_month)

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


def _housing_source(year):
    return ("Model: World Bank ICP 2021 price level of actual housing, water, electricity, "
            f"gas and other fuels, United States = 100, moved to {year} with the change in "
            "the private consumption price level (PA.NUS.PRVT.PP / PA.NUS.FCRF), "
            f"data year {ICP_YEAR}, {ICP_URL}")


def _parts_source(year):
    series = ", ".join(f"{name.replace('_', ' ')} {code}" for name, code in ICP_PARTS.items())
    return (f"Model: World Bank ICP 2021 price levels (series {series}), United States = 100, "
            f"moved to {year} with the change in the private consumption price level "
            f"(PA.NUS.PRVT.PP / PA.NUS.FCRF), data year {ICP_YEAR}, "
            + ICP_SERIES_URL.format(series=";".join(ICP_PARTS.values())))


def _against_us(levels, iso3):
    return 100 * levels[iso3] / levels["USA"] if iso3 in levels and levels.get("USA") else None


def build_wb_facts(series_by_indicator, index, run_month, breaks=None, housing=None, parts=None):
    """housing is {iso3: ICP price level}, as parse_icp returns it, and parts holds one such
    table for each name in ICP_PARTS."""
    codes = set()
    for series in series_by_indicator.values():
        codes.update(series)
    countries = {}
    for iso3 in sorted(codes):
        iso2 = index.get(iso3)
        if iso2 is None:
            continue
        gains = []
        levels = {name: _against_us(table, iso3) for name, table in (parts or {}).items()}
        facts = _country_facts(
            lambda ind, iso3=iso3: series_by_indicator.get(ind, {}).get(iso3, {}), run_month,
            REDENOMINATIONS.get(iso3), gains, _against_us(housing or {}, iso3),
            {name: level for name, level in levels.items() if level is not None})
        if breaks is not None:
            breaks.extend((iso2, gain) for gain in gains)
        if facts:
            countries[iso2] = {"facts": facts}
    return {"countries": countries}


def main():
    import datetime
    doc, languages = common.load_data(common.DATA_DIR)
    index = common.iso3_index(doc["countries"])
    codes = known_codes(index)
    series = {code: parse_wb(fetch_indicator(code, SOURCES.get(code), codes if code in SOURCES else None)) for code in INDICATORS}
    breaks = []
    batch = build_wb_facts(series, index, datetime.date.today().strftime("%Y-%m"), breaks,
                           fetch_icp(), {name: fetch_icp(code) for name, code in ICP_PARTS.items()})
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
    for iso2, gain in breaks:
        print(f"{iso2}: currency_change_5y_pct {gain} not written, probable change of "
              "currency: add it to REDENOMINATIONS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
