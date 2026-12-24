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
ACQ_COLUMNS = ("iso3", "year", "mode_id", "article")

# 3 is citizenship at birth for members of a named group only.
BIRTH = {"0": "no", "1": "yes", "2": "conditional", "3": "no"}
EXTENDED_TO_CHILD = ("1", "2")        # A14: together with the parent
TRANSFERRED_TO_CHILD = ("1", "2")     # A09: in a step of their own, afterwards
# A13 is together with the spouse, A08 through marriage to a citizen. The other
# codes are for one sex only.
SPOUSE_AT_ONCE = {"wife": ("1", "2", "3", "4"), "husband": ("1", "2")}
SPOUSE_LATER = {"wife": ("1", "2", "3", "4", "6"), "husband": ("1", "2", "5", "6")}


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


def _birth(row):
    code = row["A02a_cat"]
    if code not in BIRTH:
        raise ValueError(f"GLOBALCIT {row['iso3']}: unknown A02a_cat '{code}'")
    return BIRTH[code], ("A02a",)


def _children(row):
    if row["A14_cat"] in EXTENDED_TO_CHILD:
        return "yes", ("A14",)
    return "later" if row["A09_cat"] in TRANSFERRED_TO_CHILD else "no", ("A14", "A09")


def _spouse(row):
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


def build_facts(rows, acq, index, run_month, version):
    """A batch of the three facts from the latest year in the file."""
    if not rows:
        raise ValueError("GLOBALCIT country-year file has no data rows")
    year = max(int(r["year"]) for r in rows)
    articles = {(r["iso3"], r["mode_id"]): r["article"] for r in acq if int(r["year"]) == year}
    countries = {}
    for row in rows:
        iso2 = index.get(row["iso3"])
        # A06_cat NA: the country's modes of acquisition were not coded.
        if int(row["year"]) != year or iso2 is None or row["A06_cat"] == "NA":
            continue
        facts = {}
        for key, rule in RULES.items():
            value, modes = rule(row)
            facts[key] = {
                "value": value, "date": run_month, "tier": "B", "data_year": year,
                "source": f"GLOBALCIT Citizenship Law Dataset v{version} (Vink et al. 2026), "
                          f"CC BY 4.0, {_cited(modes, articles, row['iso3'])}, "
                          f"law on 1 January {year}, {HANDLE}"}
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
        batch = build_facts(rows, acq, common.iso3_index(doc["countries"]),
                            datetime.date.today().strftime("%Y-%m"), version)
    except (OSError, ValueError) as error:
        print(f"GLOBALCIT import failed, nothing written: {error}")
        return 1
    new_doc, new_langs, problems = common.merge(doc, languages, batch, "law")
    if problems:
        print("\n".join(problems))
        return 1
    common.write_data(args.data_dir, new_doc, new_langs)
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
