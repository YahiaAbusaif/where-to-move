"""Remove a fact key wherever its source contains some text."""

import argparse
import sys

from tools.common import DATA_DIR, drop_facts, load_data, write_data


def main(argv=None):
    p = argparse.ArgumentParser(prog="tools.drop_facts")
    p.add_argument("key")
    p.add_argument("text")
    p.add_argument("--data-dir", default=str(DATA_DIR))
    args = p.parse_args(argv)
    doc, languages = load_data(args.data_dir)
    changed = drop_facts(doc, args.key, args.text)
    if changed:
        write_data(args.data_dir, doc, languages)
    print(" ".join(changed) if changed else "no changes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
