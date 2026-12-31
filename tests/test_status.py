import contextlib
import io
import json
import pathlib
import re
import tempfile
import unittest

from tests import helpers  # puts wtm on the path
from tools import common, status
from wtm.constants import FACT_SPECS


def record(value, tier="A", date="2026-01", source="Somewhere", **extra):
    return {"value": value, "date": date, "source": source, "tier": tier, **extra}


def country(**facts):
    return {"name": "Portugal", "facts": facts}


def rows(text):
    """Table rows as lists of cells, split on pipes that are not escaped."""
    return [[cell.strip() for cell in re.split(r"(?<!\\)\|", line)[1:-1]]
            for line in text.splitlines() if line.startswith("|")][2:]


class BuildTest(unittest.TestCase):
    def provenance(self, **facts):
        return status.build({"PT": country(**facts)})["provenance/PT.md"]

    def test_one_status_file_and_one_file_per_country(self):
        files = status.build({"PT": country(), "AF": country()})
        self.assertEqual(sorted(files), ["STATUS.md", "provenance/AF.md", "provenance/PT.md"])
        for text in files.values():
            first = text.splitlines()[0]
            self.assertIn("python -m tools.status", first)
            self.assertIn("lost", first)
            self.assertNotIn("\r", text)

    def test_tier_legend_is_the_one_in_sources(self):
        sources = (helpers.SKILL_DIR / "data" / "SOURCES.md").read_text(encoding="utf-8")
        legend = re.search(r"A official, .*? and estimates\.", sources.splitlines()[2]).group(0)
        self.assertIn(f"Tier: {legend}", self.provenance(cpi=record(61)))

    def test_fact_row(self):
        text = self.provenance(cpi=record(61, tier="B", date="2026-02", data_year=2024),
                               coast=record(True))
        self.assertEqual(sorted(rows(text)), [
            ["coast", "true", "A", "2026-01", "not given", "Somewhere"],
            ["cpi", "61", "B", "2026-02", "2024", "Somewhere"],
        ])

    def test_pipes_and_line_breaks_keep_the_row_whole(self):
        text = self.provenance(cpi=record("x|y", source="a | b\nc\r\nd\\|e"))
        self.assertEqual(rows(text), [
            ["cpi", r"x\|y", "A", "2026-01", "not given", r"a \| b<br>c<br>d\\\|e"]])

    def test_routes_and_dictionaries_are_compact_json(self):
        text = self.provenance(
            residence_routes=record([{"type": "work", "min_age": None}]),
            religion_shares=record({"muslims": 0.5, "christians": 0.5}))
        cells = {row[0]: row[1] for row in rows(text)}
        self.assertEqual(cells["residence_routes"], '[{"min_age":null,"type":"work"}]')
        self.assertEqual(cells["religion_shares"], '{"christians":0.5,"muslims":0.5}')

    def test_null_and_text_values(self):
        text = self.provenance(pr_years=record(None), dual_citizenship=record("yes"))
        cells = {row[0]: row[1] for row in rows(text)}
        self.assertEqual(cells["pr_years"], "null")
        self.assertEqual(cells["dual_citizenship"], "yes")

    def test_status_rows_by_code(self):
        files = status.build({
            "PT": country(cpi=record(61, date="2026-02"), coast=record(True, tier="C"),
                          pr_years=record(None, tier="C", date="2025-11")),
            "AF": {"name": "Afghanistan", "facts": {}},
        })
        af, pt = rows(files["STATUS.md"])
        self.assertEqual(af[:6], ["AF", "Afghanistan", "none", "0", "0", "0"])
        self.assertEqual(af[6], ", ".join(FACT_SPECS))
        self.assertEqual(pt[:6], ["PT", "Portugal", "2026-02", "1", "0", "2"])
        self.assertEqual(pt[6].split(", "),
                         [k for k in FACT_SPECS if k not in ("cpi", "coast", "pr_years")])

    def test_study_facts_have_a_table_and_rows_of_their_own(self):
        study = {"PT": {"facts": {"work_hours": record(20, date="2026-12"), "proof_funds_usd": record(None, tier="C")}}}
        files = status.build({"PT": country(cpi=record(61)), "AF": country()}, study)
        table = files["STATUS.md"].split("## Study facts")[1]
        self.assertEqual(rows(table), [["PT", "Portugal", "2026-12", "1", "0", "1", "proof_funds_usd",
                                        "teaching, equal_treatment, stay_after_months, degree_years"]])
        page = files["provenance/PT.md"].split("## Study facts")[1]
        self.assertEqual(rows(page)[0], ["work_hours", "20", "A", "2026-12", "not given", "Somewhere"])
        self.assertNotIn("Study facts", files["provenance/AF.md"])
        self.assertNotIn("Study facts", status.build({"PT": country()})["STATUS.md"])

    def test_nothing_missing(self):
        facts = {key: record(None) for key in FACT_SPECS}
        files = status.build({"PT": country(**facts)})
        self.assertEqual(rows(files["STATUS.md"])[0][6], "none")

    def test_order_does_not_depend_on_input_order(self):
        a = {"PT": country(cpi=record(61), coast=record(True)), "AF": country()}
        b = {"AF": country(), "PT": country(coast=record(True), cpi=record(61))}
        self.assertEqual(status.build(a), status.build(b))
        facts = [row[0] for row in rows(status.build(a)["provenance/PT.md"])]
        self.assertEqual(facts, [k for k in FACT_SPECS if k in ("cpi", "coast")])


class MainTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)
        (self.dir / "languages.json").write_text("{}", encoding="utf-8")
        self.save({"AF": country(), "PT": country(cpi=record(61))})

    def save(self, countries):
        (self.dir / "countries.json").write_text(
            json.dumps({"countries": countries}), encoding="utf-8")

    def run_status(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = status.main(["--data-dir", str(self.dir), *args])
        return code, out.getvalue()

    def snapshot(self):
        return {p.relative_to(self.dir).as_posix(): p.read_bytes()
                for p in self.dir.rglob("*.md")}

    def test_writes_files_with_lf(self):
        self.assertEqual(self.run_status()[0], 0)
        files = self.snapshot()
        self.assertEqual(sorted(files), ["STATUS.md", "provenance/AF.md", "provenance/PT.md"])
        self.assertFalse(any(b"\r" in body for body in files.values()))
        self.assertEqual(self.run_status("--check")[0], 0)

    def test_check_writes_nothing(self):
        code, out = self.run_status("--check")
        self.assertEqual(code, 1)
        self.assertEqual(self.snapshot(), {})
        self.assertIn("python -m tools.status", out)

    def test_check_names_a_changed_file(self):
        self.run_status()
        self.save({"AF": country(), "PT": country(cpi=record(62))})
        before = self.snapshot()
        code, out = self.run_status("--check")
        self.assertEqual(code, 1)
        self.assertIn("provenance/PT.md", out)
        self.assertNotIn("provenance/AF.md", out)
        self.assertEqual(self.snapshot(), before)

    def test_check_ignores_windows_line_ends(self):
        self.run_status()
        for name, body in self.snapshot().items():
            (self.dir / name).write_bytes(body.replace(b"\n", b"\r\n"))
        self.assertEqual(self.run_status("--check")[0], 0)

    def test_a_gone_code_loses_its_file(self):
        self.run_status()
        self.save({"PT": country(cpi=record(61))})
        code, out = self.run_status("--check")
        self.assertEqual(code, 1)
        self.assertIn("provenance/AF.md", out)
        self.assertTrue((self.dir / "provenance" / "AF.md").exists())
        self.assertEqual(self.run_status()[0], 0)
        self.assertFalse((self.dir / "provenance" / "AF.md").exists())
        self.assertEqual(self.run_status("--check")[0], 0)


class ShippedFilesTest(unittest.TestCase):
    def test_match_the_data(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = status.main(["--check"])
        self.assertEqual(code, 0, "The data changed. Run `python -m tools.status` and commit "
                                  "data/STATUS.md and data/provenance/.\n" + out.getvalue())

    def test_codes_stay_apart_without_case(self):
        codes = list(common.load_data(common.DATA_DIR)[0]["countries"])
        self.assertEqual(len({c.lower() for c in codes}), len(codes))


class LinkTest(unittest.TestCase):
    def test_a_source_cannot_hide_an_address_behind_words(self):
        self.assertNotIn("](", status._cell("[official page](https://odd.example/x)"))


if __name__ == "__main__":
    unittest.main()
