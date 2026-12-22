"""Merge a research batch (or supplement) into the data files."""

import argparse
import json
import sys

from tools.common import DATA_DIR, load_data, merge, write_data


def main(argv=None):
    p = argparse.ArgumentParser(prog="tools.merge_facts")
    p.add_argument("batch")
    p.add_argument("--supplement", action="store_true")
    p.add_argument("--data-dir", default=str(DATA_DIR))
    args = p.parse_args(argv)
    with open(args.batch, encoding="utf-8-sig") as f:
        batch = json.load(f)
    doc, languages = load_data(args.data_dir)
    owner = "supplement" if args.supplement else "research"
    new_doc, new_langs, problems = merge(doc, languages, batch, owner)
    if problems:
        for line in problems:
            print(line)
        return 1
    write_data(args.data_dir, new_doc, new_langs)
    countries = batch.get("countries") or {}
    facts = sum(len(c.get("facts") or {}) for c in countries.values())
    print(f"merged {len(countries)} countries, {facts} facts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
