import contextlib
import io
import json
import pathlib
import tempfile
import unittest
import zipfile
from xml.sax.saxutils import escape

from tests import helpers  # noqa: F401  puts wtm on the path
from tools.importers import leiden

HEADER = ["University", "ROR_ID", "Country", "Field", "Period", "Core_pubs_only", "Frac_counting", "P", "PP_top_10"]
NEW, OLD = "2021–2024", "2020–2023"
ALL, HEALTH = "All sciences", "Biomedical and health sciences"


def row(name, country, field=ALL, period=NEW, core=1, frac=1, papers=500, share=0.1234):
    return [name, "x", country, field, period, core, frac, papers, share]


def workbook(path, *sheets):
    """A small workbook built like the real one: shared texts, an explanation sheet, then the results."""
    texts = []

    def cell(letter, number, value):
        if value is None:
            return ""
        if isinstance(value, str):
            texts.append(value)
            return f'<c r="{letter}{number}" s="5" t="s"><v>{len(texts) - 1}</v></c>'
        return f'<c r="{letter}{number}" s="6"><v>{value}</v></c>'

    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/worksheets/sheet1.xml", '<worksheet><sheetData><row r="1"><c r="A1"><v>3</v></c></row></sheetData></worksheet>')
        for i, rows in enumerate(sheets, 2):
            body = "".join(f'<row r="{n}" spans="1:9">' + "".join(cell("ABCDEFGHI"[c], n, v) for c, v in enumerate(r)) + "</row>"
                           for n, r in enumerate([HEADER, *rows], 1))
            z.writestr(f"xl/worksheets/sheet{i}.xml", f"<worksheet><sheetData>{body}</sheetData></worksheet>")
        z.writestr("xl/sharedStrings.xml", "<sst>" + "".join(f"<si><t>{escape(t)}</t></si>" for t in texts) + "</sst>")


class LeidenTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = pathlib.Path(folder.name)

    def run_main(self, *sheets):
        workbook(self.dir / "results.xlsx", *sheets)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = leiden.main([str(self.dir / "results.xlsx"), "--out", str(self.dir / "universities.json")])
        path = self.dir / "universities.json"
        return code, out.getvalue(), json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

    def universities(self, *sheets):
        return self.run_main(*sheets)[2]["universities"]

    def test_one_row_a_university_with_every_area(self):
        code, out, doc = self.run_main([row("A & B University", "Germany"), row("A & B University", "Germany", HEALTH, share=0.2)],
                                       [row("Other University", "Egypt", share=0.05)])
        self.assertEqual((code, doc["min_publications"], doc["period"]), (0, 100, "2021-2024"))
        self.assertEqual(doc["areas"], ["all", "health", "life_earth", "maths_computing", "physical_engineering",
                                        "social_humanities"])
        self.assertEqual(doc["universities"], [["A & B University", "DE", 12.3, 20.0, None, None, None, None],
                                               ["Other University", "EG", 5.0, None, None, None, None, None]])
        self.assertIn("2 universities in 2 countries", out)

    def test_only_the_latest_period_core_publications_and_fractional_counting(self):
        self.assertEqual(self.universities([
            row("One", "Germany", period=OLD, share=0.5), row("One", "Germany", core=0, share=0.6),
            row("One", "Germany", frac=0, share=0.7), row("One", "Germany")]),
            [["One", "DE", 12.3, None, None, None, None, None]])

    def test_under_a_hundred_publications_is_unknown(self):
        self.assertEqual(self.universities([
            row("One", "Germany", papers=100), row("One", "Germany", HEALTH, papers=99.9), row("Small", "Germany", papers=40)]),
            [["One", "DE", 12.3, None, None, None, None, None]])

    def test_hong_kong_and_macau_are_listed_under_china(self):
        names = ["University of Hong Kong", "University of Macau", "Macao Polytechnic University", "Chongqing University"]
        self.assertEqual({r[0]: r[1] for r in self.universities([row(n, "China") for n in names])},
                         dict(zip(names, ["HK", "MO", "MO", "CN"])))

    def test_names_that_the_data_spells_in_another_way(self):
        names = ["Turkey", "Ivory Coast", "Palestinian Territory", "Democratic Republic of the Congo"]
        self.assertEqual({r[0]: r[1] for r in self.universities([row(n, n) for n in names])},
                         dict(zip(names, ["TR", "CI", "PS", "CD"])))

    def test_an_unknown_country_or_field_stops_the_import(self):
        for bad in (row("One", "Atlantis"), row("One", "Germany", "Alchemy")):
            code, out, doc = self.run_main([bad])
            self.assertEqual((code, doc), (1, None))
            self.assertIn("Atlantis" if "Atlantis" in bad else "Alchemy", out)
