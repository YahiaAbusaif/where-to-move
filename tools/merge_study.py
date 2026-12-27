"""Merge a research batch into study.json, or with --schemes into scholarships.json. A batch with a problem changes
nothing."""

import argparse
import json
import sys

from tools.common import DATA_DIR, load_data, load_study, write_study
from wtm.study_data import merge_facts, validate_study


def _merged_schemes(stored, batch):
    """The stored schemes with those of the batch in place of the same key, by key."""
    return [scheme for _key, scheme in sorted({s["key"]: s for s in [*stored, *batch]}.items())]


def main(argv=None):
    p = argparse.ArgumentParser(prog="tools.merge_study")
    p.add_argument("batch")
    p.add_argument("--schemes", action="store_true", help="the batch is a list of scholarship schemes")
    p.add_argument("--data-dir", default=str(DATA_DIR))
    args = p.parse_args(argv)
    with open(args.batch, encoding="utf-8-sig") as f:
        batch = json.load(f)
    doc, languages = load_data(args.data_dir)
    study, schemes, universities, groups = load_study(args.data_dir)
    if args.schemes:
        schemes = _merged_schemes(schemes, batch)
        done = f"merged {len(batch)} schemes"
    else:
        study = {"countries": merge_facts(study.get("countries", {}), batch["countries"])}
        facts = sum(len(c["facts"]) for c in batch["countries"].values())
        done = f"merged {len(batch['countries'])} countries, {facts} facts"
    problems = validate_study(study, schemes, universities, groups, doc["countries"], languages)
    if problems:
        print("\n".join(problems))
        return 1
    write_study(args.data_dir, "scholarships" if args.schemes else "study", schemes if args.schemes else study)
    print(done)
    return 0


if __name__ == "__main__":
    sys.exit(main())
