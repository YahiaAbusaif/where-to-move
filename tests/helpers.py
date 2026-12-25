import csv
import io
import pathlib
import sys
import unittest
import zipfile

REPO = pathlib.Path(__file__).resolve().parent.parent
FIXTURES = REPO / "tests" / "fixtures"
SCRIPTS = REPO / "skills" / "where-to-move" / "scripts"
SKILL_DIR = REPO / "skills" / "where-to-move"

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


VISA_TABLE = SKILL_DIR / "data" / "visa-matrix.csv"


def need_visa_table():
    """The numbers of some tests rest on the real visa table, which may be deleted (see maintaining-data.md)."""
    if not VISA_TABLE.exists():
        raise unittest.SkipTest("no visa table")


GLOBALCIT_CODES = {"A02a_cat": "0", "A06_cat": "1", "A08_cat": "0", "A09_cat": "0",
                   "A13_cat": "0", "A14_cat": "0", "A06a_yrs_cat": "5", "A06b_cat": "0"}


def globalcit_row(iso3, iso2="", year=2024, **codes):
    """One country-year row. A code is given by its mode, for example A14="2"."""
    row = {"iso2": iso2, "iso3": iso3, "country": iso3, "year": str(year), **GLOBALCIT_CODES}
    row.update({f"{mode}_cat": value for mode, value in codes.items()})
    return row


def _csv_text(rows):
    out = io.StringIO()
    writer = csv.DictWriter(out, list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def build_globalcit_zip(path, rows, acq, version="3.1"):
    """A small copy of the GLOBALCIT download: a top folder, and the __MACOSX
    copies a Mac adds, which are not CSV."""
    top = f"GLOBALCIT Citizenship Law v{version}/Data/"
    with zipfile.ZipFile(path, "w") as z:
        for name, table in ((f"data_v{version}_country-year.csv", rows),
                            (f"data_v{version}_country-year-mode_acq.csv", acq)):
            z.writestr(f"__MACOSX/{top}._{name}", b"\x00\x05\x16\x07")
            z.writestr(top + name, _csv_text(table))
