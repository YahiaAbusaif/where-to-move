"""Report fact coverage and countries missing researched facts."""

import argparse
import json
import sys

from tools.common import BATCHES_PATH, DATA_DIR, RESEARCHED_KEYS, load_data, load_study
from wtm.constants import FACT_SPECS, STUDY_SPECS


def absent(country, keys):
    """The keys the country has no fact for. A null value is a fact."""
    return [k for k in keys if k not in country.get("facts", {})]


def study_lines(study):
    """One line for each study fact: known, looked for and not found, and the covered countries that lack it."""
    for key in STUDY_SPECS:
        values = {code: country["facts"].get(key) for code, country in sorted(study.items())}
        known = sum(1 for r in values.values() if r and r["value"] is not None)
        nothing = sum(1 for r in values.values() if r and r["value"] is None)
        lacking = ", ".join(code for code, r in values.items() if r is None)
        yield (f"study {key}: {known} known, {nothing} stored as not found, of {len(values)} countries"
               + (f", missing in {lacking}" if lacking else ""))


def main(argv=None):
    p = argparse.ArgumentParser(prog="tools.coverage")
    p.add_argument("--batch")
    p.add_argument("--data-dir", default=str(DATA_DIR))
    args = p.parse_args(argv)
    doc, _ = load_data(args.data_dir)
    countries = doc["countries"]
    for key in sorted(FACT_SPECS):
        have = sum(1 for c in countries.values() if key in c.get("facts", {}))
        print(f"{key}: {have}/{len(countries)}")
    codes = sorted(countries)
    if args.batch:
        with open(BATCHES_PATH, encoding="utf-8") as f:
            batches = json.load(f)
        if args.batch not in batches:
            print(f"unknown batch {args.batch}")
            return 1
        wanted = set(batches[args.batch]["codes"])
        codes = [c for c in codes if c in wanted]
    missing = 0
    for code in codes:
        lacking = absent(countries[code], sorted(RESEARCHED_KEYS))
        if lacking:
            missing += 1
            print(f"{code}: {', '.join(lacking)}")
    print(f"{missing} countries missing researched facts")
    study = load_study(args.data_dir)[0].get("countries", {})
    if study:
        print("\n".join(study_lines(study)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
