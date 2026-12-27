"""University level from the CWTS Leiden Ranking Open Edition: the share of a university's publications that are in the
top 10 percent of their field, one row a university. The file is large, so its rows are read one at a time."""

import argparse
import html
import json
import pathlib
import re
import sys
import zipfile

from tools.common import DATA_DIR, data, load_data

SOURCE = "CWTS Leiden Ranking Open Edition 2026, https://zenodo.org/records/23598718 (CC0 1.0)"
# With fewer, a handful of much cited papers puts a university above all the large ones.
MIN_PUBLICATIONS = 500
FIELDS = {"All sciences": "all", "Biomedical and health sciences": "health", "Life and earth sciences": "life_earth",
          "Mathematics and computer science": "maths_computing",
          "Physical sciences and engineering": "physical_engineering",
          "Social sciences and humanities": "social_humanities"}
AREAS = list(FIELDS.values())
COUNTRIES = {"Turkey": "TR", "Ivory Coast": "CI", "Palestinian Territory": "PS", "Democratic Republic of the Congo": "CD"}
# Universities that the ranking lists under China.
UNDER_CHINA = {"Hong Kong": "HK", "Macau": "MO", "Macao": "MO"}
COLUMNS = ("University", "Country", "Field", "Period", "Core_pubs_only", "Frac_counting", "P", "PP_top_10")
CELL = re.compile(r'<c r="([A-Z]+)\d+"([^>]*?)(?:/>|>(?:<f>[^<]*</f>)?<v>([^<]*)</v></c>)')


def _texts(book):
    xml = book.read("xl/sharedStrings.xml").decode("utf-8")
    return [html.unescape("".join(re.findall(r"<t(?: [^>]*)?>([^<]*)</t>", item)))
            for item in re.findall(r"<si>(.*?)</si>", xml, re.S)]


def _rows(book, sheet):
    """The text of each row of a sheet, without holding the sheet in memory."""
    rest = b""
    with book.open(sheet) as f:
        while block := f.read(1 << 22):
            *rows, rest = (rest + block).split(b"</row>")
            for row in rows:
                yield row[row.rfind(b"<row "):].decode("utf-8")


def _records(book):
    """(university, country, field, period, publications, share) of each row on core publications, counted by share."""
    texts = _texts(book)

    def value(attributes, raw):
        return texts[int(raw)] if 't="s"' in attributes else raw

    for sheet in sorted(n for n in book.namelist() if n.startswith("xl/worksheets/sheet")):
        columns = None
        for row in _rows(book, sheet):
            if columns is None:
                header = {value(a, raw): letter for letter, a, raw in CELL.findall(row) if 't="s"' in a and raw}
                if not set(COLUMNS) <= set(header):
                    break
                columns = [header[name] for name in COLUMNS]
                last = max(columns, key=lambda letter: (len(letter), letter))
                continue
            cells, wanted = {}, True
            for cell in CELL.finditer(row):
                letter, attributes, raw = cell.groups()
                if letter in columns and raw:
                    cells[letter] = value(attributes, raw)
                    wanted = letter not in columns[4:6] or raw == "1"
                if letter == last or not wanted:
                    break
            name, country, field, period, core, frac, papers, share = (cells.get(letter) for letter in columns)
            if wanted and core == "1" and frac == "1":
                yield name, country, field, period, float(papers or 0), share


def _code(name, country, codes):
    if country == "China":
        return next((code for place, code in UNDER_CHINA.items() if place in name), "CN")
    return COUNTRIES.get(country) or codes.get(country)


def read(path, codes):
    """(universities.json, problems) from the results workbook. codes: country name to code."""
    latest, found, problems = "", {}, set()
    with zipfile.ZipFile(path) as book:
        for name, country, field, period, papers, share in _records(book):
            code, area = _code(name, country, codes), FIELDS.get(field)
            if not code or not area:
                problems.add(f"unknown country {country}" if not code else f"unknown field {field}")
            if period > latest:
                latest, found = period, {}
            if period == latest and share is not None and papers >= MIN_PUBLICATIONS:
                found.setdefault((name, code), {})[area] = round(float(share) * 100, 1)
    universities = [[name, code, *(shares.get(area) for area in AREAS)] for (name, code), shares in sorted(
        found.items(), key=lambda item: (item[0][1] or "", item[0][0]))]
    return {"source": SOURCE, "period": latest.replace("–", "-"), "min_publications": MIN_PUBLICATIONS, "areas": AREAS,
            "universities": universities}, sorted(problems)


def _dump(doc):
    """JSON with one line a university, so that a new edition shows in a diff."""
    head = json.dumps({k: v for k, v in doc.items() if k != "universities"}, ensure_ascii=False, indent=1)
    rows = ",\n".join("  " + json.dumps(row, ensure_ascii=False, separators=(",", ":")) for row in doc["universities"])
    return head[:-2] + ',\n "universities": [\n' + rows + "\n ]\n}\n"


def main(argv=None):
    p = argparse.ArgumentParser(prog="tools.importers.leiden")
    p.add_argument("file", help="the results workbook of the open edition")
    p.add_argument("--out", default=str(DATA_DIR / "universities.json"))
    args = p.parse_args(argv)
    countries = load_data(DATA_DIR)[0]["countries"]
    doc, problems = read(args.file, {c["name"]: code for code, c in countries.items()})
    if problems or not doc["universities"]:
        print("\n".join(problems) or "no results in the file")
        return 1
    data.write_text(pathlib.Path(args.out), _dump(doc))
    print(f"{len(doc['universities'])} universities in {len({row[1] for row in doc['universities']})} countries, "
          f"{doc['period']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
