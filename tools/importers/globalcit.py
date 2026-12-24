"""Import who else gets citizenship from the GLOBALCIT Citizenship Law Dataset (CC BY 4.0).

A person downloads the zip, so the importer takes its path. It reads inside the
zip and extracts nothing."""

import argparse
import csv
import datetime
import io
import re
import sys
import zipfile

from tools import common

HANDLE = "https://hdl.handle.net/1814/73190"
YEAR_SUFFIX = "_country-year.csv"
ACQ_SUFFIX = "_country-year-mode_acq.csv"
YEAR_COLUMNS = ("iso3", "year", "A02a_cat", "A06_cat", "A08_cat", "A09_cat", "A13_cat", "A14_cat")
ACQ_COLUMNS = ("iso3", "year", "mode_id", "article", "specification")

# The codes of the codebook. Anything else stops the import.
KNOWN = {"A08": "01234567", "A09": "012", "A13": "01234", "A14": "012"}
# 3 is citizenship at birth for members of a named group only.
BIRTH = {"0": "no", "1": "yes", "2": "conditional", "3": "no"}
EXTENDED_TO_CHILD = ("1", "2")        # A14: together with the parent
TRANSFERRED_TO_CHILD = ("1", "2")     # A09: in a step of their own, afterwards
# A13 is together with the spouse, A08 through marriage to a citizen. The other
# codes are for one sex only.
SPOUSE_AT_ONCE = {"wife": ("1", "2", "3", "4"), "husband": ("1", "2")}
SPOUSE_LATER = {"wife": ("1", "2", "3", "4", "6"), "husband": ("1", "2", "5", "6")}

FATHER = "through the father only"
OR_MOTHER = "through the father, or a widowed or unmarried mother"
# Children get it through a man only. The category codes do not say so, so this
# was read from the text of the mode: (mode, words for the source).
BY_FATHER = {
    "ARG": ("A09", FATHER),     # ARG 3
    "BHR": ("A14", FATHER),     # BAH 6(4)
    "CIV": ("A14", OR_MOTHER),  # CIV 45, 46
    "DOM": ("A14", OR_MOTHER),  # DOR 4
    "IRN": ("A14", FATHER),     # IRN 984
    "JOR": ("A14", FATHER),     # JOR 3(3), 9
    "KIR": ("A14", FATHER),     # KIR 7(3), 7(4)
    "LBN": ("A14", FATHER),     # LEB 4
    "SAU": ("A14", FATHER),     # SAU 14
    "SDN": ("A14", FATHER),     # SUD 7(4)
    "SOM": ("A14", FATHER),     # SOM 14(1)
    "SUR": ("A14", OR_MOTHER),  # SUR 10
    "TGO": ("A14", FATHER),     # Children's Code 20
    "TUN": ("A14", OR_MOTHER),  # TUN 25
    "YEM": ("A14", FATHER),     # YEM 9
}
NAMES_A_FATHER = re.compile(r"\b(fathers?|male|man|men)\b", re.I)


def _read_table(z, suffix, columns):
    names = [n for n in z.namelist()
             if n.endswith(suffix) and not n.startswith("__MACOSX/")
             and not n.rsplit("/", 1)[-1].startswith("._")]
    if len(names) != 1:
        raise ValueError(f"not the GLOBALCIT download: {len(names)} files end in {suffix}")
    reader = csv.DictReader(io.StringIO(z.read(names[0]).decode("utf-8-sig")))
    missing = [c for c in columns if c not in (reader.fieldnames or [])]
    if missing:
        raise ValueError(f"not the GLOBALCIT download: {names[0]} lacks {', '.join(missing)}")
    return list(reader), names[0]


def read_zip(path):
    """(country-year rows, acquisition rows, version of the dataset)."""
    try:
        with zipfile.ZipFile(path) as z:
            rows, name = _read_table(z, YEAR_SUFFIX, YEAR_COLUMNS)
            acq, _ = _read_table(z, ACQ_SUFFIX, ACQ_COLUMNS)
    except zipfile.BadZipFile:
        raise ValueError("not the GLOBALCIT download: it is not a zip file")
    version = re.search(r"data_v(\d+(?:\.\d+)*)_country-year\.csv$", name)
    if not version:
        raise ValueError(f"not the GLOBALCIT download: no version in the name {name}")
    return rows, acq, version.group(1)


def _code(row, mode, known):
    code = row[f"{mode}_cat"]
    if code not in tuple(known):
        raise ValueError(f"GLOBALCIT {row['iso3']}: unknown {mode}_cat '{code}'")
    return code


def _birth(row):
    return BIRTH[_code(row, "A02a", BIRTH)], ("A02a",)


def _children(row):
    for mode in ("A14", "A09"):
        _code(row, mode, KNOWN[mode])
    if row["A14_cat"] in EXTENDED_TO_CHILD:
        return "yes", ("A14",)
    return "later" if row["A09_cat"] in TRANSFERRED_TO_CHILD else "no", ("A14", "A09")


def _spouse(row):
    for mode in ("A13", "A08"):
        _code(row, mode, KNOWN[mode])
    value = {}
    for who in ("wife", "husband"):
        if row["A13_cat"] in SPOUSE_AT_ONCE[who]:
            value[who] = "with_you"
        else:
            value[who] = "later" if row["A08_cat"] in SPOUSE_LATER[who] else "no"
    return value, ("A13", "A08")


RULES = {"citizenship_by_birth": _birth, "children_follow": _children, "spouse_follows": _spouse}


def _cited(modes, articles, iso3):
    parts = []
    for mode in modes:
        article = " ".join(articles.get((iso3, mode), "").split()).rstrip("; ")
        parts.append(f"{mode} {article}".rstrip())
    return "; ".join(parts)


def _coded(rows, acq, index):
    """The latest year, its rows that have modes, by ISO2, and its mode records."""
    if not rows:
        raise ValueError("GLOBALCIT country-year file has no data rows")
    year = max(int(r["year"]) for r in rows)
    modes = {(r["iso3"], r["mode_id"]): r for r in acq if int(r["year"]) == year}
    # A06_cat NA: the country's modes of acquisition were not coded.
    coded = {index[r["iso3"]]: r for r in rows
             if int(r["year"]) == year and r["iso3"] in index and r["A06_cat"] != "NA"}
    return year, coded, modes


def _by_father(row, modes):
    """(words for the source, warning) about children getting it through a man."""
    iso3 = row["iso3"]
    if iso3 not in BY_FATHER:
        return "", None
    mode, words = BY_FATHER[iso3]
    value, used = _children(row)
    text = modes.get((iso3, mode), {}).get("specification", "")
    if value != "no" and mode in used and NAMES_A_FATHER.search(text):
        return words, None
    return "", (f"warning: {iso3} is on the father list for {mode}, but the file no longer "
                "gives it through a father there. Read the text and update BY_FATHER")


def father_warnings(rows, acq, index):
    _, coded, modes = _coded(rows, acq, index)
    return [warning for row in coded.values() for warning in [_by_father(row, modes)[1]] if warning]


def build_facts(rows, acq, index, run_month, version):
    """A batch of the three facts from the latest year in the file."""
    year, coded, modes = _coded(rows, acq, index)
    articles = {key: record["article"] for key, record in modes.items()}
    countries = {}
    for iso2, row in coded.items():
        facts = {}
        for key, rule in RULES.items():
            value, used = rule(row)
            cited = _cited(used, articles, row["iso3"])
            words = _by_father(row, modes)[0] if key == "children_follow" else ""
            if words:
                cited += f", {words}"
            facts[key] = {
                "value": value, "date": run_month, "tier": "B", "data_year": year,
                "source": f"GLOBALCIT Citizenship Law Dataset v{version} (Vink et al. 2026), "
                          f"CC BY 4.0, {cited}, law on 1 January {year}, {HANDLE}"}
        countries[iso2] = {"facts": facts}
    return {"countries": countries}


def _shown(value):
    if value is None:
        return "not settled"
    if isinstance(value, dict):
        return ", ".join(f"{who} {v}" for who, v in value.items())
    return value


def main(argv=None):
    p = argparse.ArgumentParser(prog="tools.importers.globalcit")
    p.add_argument("zip")
    p.add_argument("--data-dir", default=str(common.DATA_DIR))
    args = p.parse_args(argv)
    doc, languages = common.load_data(args.data_dir)
    try:
        rows, acq, version = read_zip(args.zip)
        index = common.iso3_index(doc["countries"])
        batch = build_facts(rows, acq, index, datetime.date.today().strftime("%Y-%m"), version)
        warnings = father_warnings(rows, acq, index)
    except (OSError, ValueError) as error:
        print(f"GLOBALCIT import failed, nothing written: {error}")
        return 1
    new_doc, new_langs, problems = common.merge(doc, languages, batch, "law")
    if problems:
        print("\n".join(problems))
        return 1
    common.write_data(args.data_dir, new_doc, new_langs)
    for warning in warnings:
        print(warning)
    counts = {}
    for code, entry in sorted(batch["countries"].items()):
        for key, fact in entry["facts"].items():
            stored = new_doc["countries"][code]["facts"][key]
            if stored != fact:
                print(f"{code}.{key}: kept {_shown(stored['value'])} "
                      f"(file says {_shown(fact['value'])})")
                continue
            values = fact["value"]
            named = values.items() if isinstance(values, dict) else [("", values)]
            for who, value in named:
                label = f"{key}.{who}" if who else key
                counts.setdefault(label, {}).setdefault(value, 0)
                counts[label][value] += 1
    print(f"GLOBALCIT v{version}: {len(batch['countries'])} countries")
    for label, values in counts.items():
        print(f"{label} written: {', '.join(f'{v} {n}' for v, n in sorted(values.items()))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
