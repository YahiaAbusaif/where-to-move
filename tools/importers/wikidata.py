"""Set ISO3 codes on every country from Wikidata (CC0)."""

import json
import urllib.parse
import urllib.request

from tools import common

ENDPOINT = "https://query.wikidata.org/sparql"
QUERY = "SELECT ?iso2 ?iso3 WHERE { ?c wdt:P297 ?iso2 ; wdt:P298 ?iso3 . }"
USER_AGENT = "where-to-move-data-tools"
FALLBACKS = {"XK": "XKX"}


def parse_iso3(payload):
    out = {}
    for row in payload["results"]["bindings"]:
        iso2 = row["iso2"]["value"]
        iso3 = row["iso3"]["value"]
        if iso2 in out and out[iso2] != iso3:
            raise ValueError(f"{iso2}: conflicting ISO3 codes {out[iso2]} and {iso3}")
        out[iso2] = iso3
    return out


def fetch_iso3():
    url = ENDPOINT + "?" + urllib.parse.urlencode({"query": QUERY, "format": "json"})
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                               "Accept": "application/sparql-results+json"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return parse_iso3(json.loads(resp.read().decode("utf-8")))


def main():
    doc, languages = common.load_data(common.DATA_DIR)
    mapping = fetch_iso3()
    for code, fallback in FALLBACKS.items():
        mapping.setdefault(code, fallback)
    missing = []
    count = 0
    for code, country in doc["countries"].items():
        if code in mapping:
            country["iso3"] = mapping[code]
            count += 1
        else:
            missing.append(code)
    if missing:
        print("no ISO3 for: " + ", ".join(missing))
        return 1
    common.write_data(common.DATA_DIR, doc, languages)
    print(f"iso3 set for {count} countries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
