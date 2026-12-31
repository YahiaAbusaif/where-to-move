"""What a plan can send back to the repo: which facts go in, and what a file from a stranger must look like."""

import copy
import datetime
import json
import pathlib
import unittest
import urllib.parse

from tests.study_helpers import load
from wtm import contribute
from wtm.contribute import (Stored, build, check_contribution, content_id, issue_link, private_in, private_values,
                            rows, table, title,
                            validate_country_facts)

TODAY = datetime.date(2026, 12, 31)
LINK = "https://example.gov/law"


def rec(value, date="2026-12", tier="A", source=f"Law on residence, {LINK}"):
    return {"value": value, "date": date, "source": source, "tier": tier}


def route(kind="work_permit", **changes):
    return dict({"type": kind, "min_income_usd_month": None, "min_funds_usd": None, "min_investment_usd": None,
                 "min_age": None, "leads_to_pr": True, "excluded_nationalities": []}, **changes)


def scheme(**changes):
    return dict(load("scholarships")[0], **changes)


def stored():
    return Stored(load("countries")["countries"], load("study")["countries"], load("scholarships"),
                  load("country-groups"), load("languages"))


def country_facts(code="AA", **facts):
    return {"countries": {code: {"facts": facts}}}


class ContributeCase(unittest.TestCase):
    def setUp(self):
        self.stored = stored()

    def build(self, facts=None, study=None, **kw):
        return build(facts, study, self.stored, TODAY, **kw)

    def store(self, code, key, record):
        self.stored.countries[code]["facts"][key] = record

    def names(self, content):
        return ([f"{code}.{key}" for part in ("countries", "study") for code, c in content[part].items() for key in c["facts"]]
                + [s["key"] for s in content["scholarships"]])


class BuildTest(ContributeCase):
    def test_only_public_facts_with_a_link_go_in(self):
        content, skipped = self.build(country_facts(
            pr_years=rec(4), cpi=rec(60), climate=rec(["cold"], tier="C"), dual_citizenship=rec("no", source="the law"),
            foreign_property=rec("no", tier="C")))
        self.assertEqual(self.names(content), ["AA.pr_years"])
        self.assertEqual(sorted(where for where, _why in skipped),
                         ["AA.climate", "AA.cpi", "AA.dual_citizenship", "AA.foreign_property"])

    def test_religion_and_statistics_are_no_public_facts(self):
        content, _ = self.build(country_facts(religious_restrictions=rec("high"), religion_shares=rec({"islam": 1})))
        self.assertEqual(self.names(content), [])

    def test_rules_for_a_nationality_stay_out(self):
        teaching = {"bachelor": [], "master": []}
        content, _ = self.build(
            country_facts(residence_routes=rec([route(excluded_nationalities=["DD"])])),
            {"countries": {"AA": {"facts": {"work_hours": rec(20), "equal_treatment": rec(
                {"passports": ["DD"], "teaching": teaching, "no_limits": True})}}}})
        self.assertEqual(self.names(content), ["AA.residence_routes", "AA.work_hours"])
        for word in ("excluded_nationalities", "equal_treatment", "DD"):
            self.assertNotIn(word, json.dumps(content))

    def test_routes_that_differ_only_in_nationalities_are_unchanged(self):
        self.store("AA", "residence_routes", rec([route(excluded_nationalities=["CC"]), route("study")]))
        content, _ = self.build(country_facts(residence_routes=rec([route("study"), route()])))
        self.assertEqual(self.names(content), [])

    def test_only_the_known_parts_of_a_record_go_in(self):
        content, _ = self.build(
            country_facts(residence_routes=dict(rec([route(note="good for Mona")]), note="she likes it")),
            {"scholarships": [scheme(key="new", note="for Mona")]})
        self.assertEqual(self.names(content), ["AA.residence_routes", "new"])
        self.assertNotIn("note", json.dumps(content))

    def test_what_counts_as_worth_sending(self):
        for old, new, kind in (((5, "2026-12"), (4, "2026-12"), "changed"), ((5, "2026-05"), (5, "2026-12"), "confirmed"),
                               ((5, "2026-06"), (5, "2026-12"), None), ((5, "2026-12"), (4, "2026-11"), None),
                               ((5, "2026-05"), (5, "2026-05"), None), (None, (4, "2026-12"), "new")):
            with self.subTest(old=old, new=new):
                self.stored.countries["AA"]["facts"].pop("pr_years", None)
                if old:
                    self.store("AA", "pr_years", rec(*old))
                content, _ = self.build(country_facts(pr_years=rec(*new)))
                self.assertEqual([r.kind for r in rows(content, self.stored)], [kind] if kind else [])

    def test_a_study_fact_that_was_not_found_stays_out(self):
        content, skipped = self.build(None, {"countries": {"AA": {"facts": {"proof_funds_usd": rec(None)}}}})
        self.assertEqual((self.names(content), [w for w, _ in skipped]), ([], ["AA.proof_funds_usd"]))

    def test_tier_b_does_not_replace_tier_a(self):
        for old_tier, taken in (("A", []), ("B", ["AA.pr_years"]), ("C", ["AA.pr_years"])):
            self.store("AA", "pr_years", rec(5, "2026-01", old_tier))
            content, skipped = self.build(country_facts(pr_years=rec(4, tier="B")))
            self.assertEqual(self.names(content), taken)
            self.assertEqual(len(skipped), 1 - len(taken))

    def test_a_country_or_scheme_can_be_left_out(self):
        facts = {"countries": {"AA": {"facts": {"pr_years": rec(4)}}, "BB": {"facts": {"pr_years": rec(9)}}}}
        study = {"countries": {"AA": {"facts": {"work_hours": rec(33)}}},
                 "scholarships": [scheme(key="s-aa", hosts=["AA", "CC"]), scheme(key="s-bb"), scheme(key="s-bb2")]}
        content, _ = self.build(facts, study, leave_out=["AA", "s-bb2"])
        self.assertEqual(self.names(content), ["BB.pr_years", "s-bb"])

    def test_text_with_something_of_theirs_is_left_out(self):
        private = ("Mona", "3725")
        for text, stays in (("needs 3,725 a month", False), ("needs 3725", False), ("needs 3.725 euro", False),
                            ("needs 3 725", False), ("needs 3,725.50", False), ("told to mona", False), ("MONA's page", False),
                            ("needs 13725", True), ("needs 13,725", True), ("needs 3,725,000", True), ("needs 37255", True),
                            ("Monaco law", True)):
            with self.subTest(text=text):
                content, skipped = self.build(country_facts(pr_years=rec(4, source=f"{text}, {LINK}")), private=private)
                self.assertEqual(self.names(content), ["AA.pr_years"] if stays else [])
                self.assertEqual([w for w, _ in skipped], [] if stays else ["AA.pr_years"])
                self.assertNotIn("3725", str(skipped))
        content, skipped = self.build(None, {"scholarships": [scheme(key="n", conditions="Ask Mona.")]}, private=private)
        self.assertEqual((self.names(content), [w for w, _ in skipped]), ([], ["n"]))

    def test_theirs_is_found_inside_an_address(self):
        for text in ("https://example.gov/mona_case", "https://example.gov/?q=3%2C725", "https://example.gov/%4Dona",
                     "https://example.gov/?a=3%252C725", "https://example.gov/for+mona"):
            with self.subTest(text=text):
                facts = country_facts(pr_years=rec(4, source=f"Law, {text}"))
                content, skipped = self.build(facts, private=("Mona", "3725"))
                self.assertEqual((self.names(content), len(skipped)), ([], 1))
                self.assertEqual(private_in(self.build(facts)[0], ("Mona", "3725")), ["AA.pr_years"])

    def test_a_text_that_names_their_own_country_stays_out(self):
        homes = contribute.home_names({"nationalities": ["BB"], "current_country": "CC", "spouse_nationalities": ["XX"]}, self.stored.countries)
        self.assertEqual(sorted(homes), ["BB", "CC"])
        name = homes["BB"]
        facts = {"countries": {code: {"facts": {"pr_years": rec(4, source=f"3 years for {name}, {LINK}")}} for code in ("AA", "BB")}}
        content, skipped = self.build(facts, homes=homes)
        self.assertEqual(self.names(content), ["BB.pr_years"])  # its own rules have to name it
        self.assertEqual([where for where, _why in skipped], ["AA.pr_years"])
        self.assertEqual(private_in(self.build(facts)[0], (), homes), ["AA.pr_years"])

    def test_what_was_sent_long_ago_can_be_sent_again(self):
        facts = lambda value, date: country_facts(pr_years=rec(value, date))
        january = {"format": 1, "countries": facts(4, "2026-01")["countries"], "study": {}, "scholarships": []}
        october = {"format": 1, "countries": facts(3, "2026-10")["countries"], "study": {}, "scholarships": []}
        self.assertEqual(self.names(self.build(facts(4, "2026-12"), sent=[january])[0]), ["AA.pr_years"])
        self.assertEqual(self.names(self.build(facts(4, "2026-01"), sent=[january])[0]), [])
        self.assertEqual(self.names(self.build(facts(4, "2026-12"), sent=[january, october])[0]), ["AA.pr_years"])
        self.assertEqual(self.names(self.build(facts(3, "2026-12"), sent=[january, october])[0]), [])

    def test_what_was_sent_is_not_offered_again(self):
        first, _ = self.build(country_facts(pr_years=rec(4)), {"scholarships": [scheme(key="n")]})
        again, _ = self.build(country_facts(pr_years=rec(4), naturalization_years=rec(9)),
                              {"scholarships": [scheme(key="n")]}, sent=[first])
        self.assertEqual(self.names(again), ["AA.naturalization_years"])
        changed, _ = self.build(country_facts(pr_years=rec(3)), sent=[first])
        self.assertEqual(self.names(changed), ["AA.pr_years"])

    def test_the_id_follows_the_content_and_not_its_order(self):
        a = rec(4)
        one, _ = self.build(country_facts(pr_years=a, naturalization_years=rec(9)),
                            {"scholarships": [scheme(key="n"), scheme(key="m")]})
        two, _ = self.build(country_facts(naturalization_years=rec(9), pr_years=dict(reversed(list(a.items())))),
                            {"scholarships": [scheme(key="m"), scheme(key="n")]})
        self.assertRegex(content_id(one), r"^[0-9a-f]{12}$")
        self.assertEqual(content_id(one), content_id(two))
        self.assertNotEqual(content_id(one), content_id(self.build(country_facts(pr_years=a))[0]))

    def test_what_the_check_refuses_is_left_out_and_named(self):
        for record in (rec(4, source=f"a <b>law</b> {LINK}"), rec(4, source=f"one\ntwo {LINK}"), rec(4, date="2027-02"),
                       rec(4, source="x" * 1500 + LINK)):
            content, skipped = self.build(country_facts(pr_years=record))
            self.assertEqual((self.names(content), [w for w, _ in skipped]), ([], ["AA.pr_years"]))

    def test_a_built_contribution_passes_the_check(self):
        content, _ = self.build(
            country_facts(pr_years=rec(4), residence_routes=rec([route(max_months=12), route("study", min_age=18)])),
            {"countries": {"BB": {"facts": {"work_hours": rec(33)}}}, "scholarships": [scheme(key="n")]})
        self.assertEqual(len(self.names(content)), 4)
        self.assertEqual(check_contribution(json.loads(json.dumps(content)), self.stored, TODAY), [])

    def test_nothing_to_send_is_an_empty_content(self):
        content, skipped = self.build()
        self.assertEqual((self.names(content), skipped), ([], []))


class RowsTest(ContributeCase):
    def test_a_row_says_what_changes_and_where_it_was_read(self):
        content, _ = self.build(country_facts(pr_years=rec(4)), {"scholarships": [scheme(key="n", name="New Grant")]})
        fact, grant = rows(content, self.stored)
        self.assertEqual((fact.where, fact.name, fact.fact, fact.old, fact.new, fact.link, fact.kind),
                         ("AA.pr_years", "Alphaland", "pr_years", 5, 4, LINK, "changed"))
        self.assertEqual((grant.where, grant.name, grant.old, grant.kind, grant.link),
                         ("n", "New Grant", None, "new", "https://example.org"))


class ShowTest(ContributeCase):
    def test_the_table_has_one_line_per_fact_and_the_whole_text(self):
        self.store("AA", "naturalization_years", rec(5, "2026-01"))
        content, _ = self.build(country_facts(pr_years=rec(4, source=f"A | B {LINK}"), naturalization_years=rec(5),
                                              residence_routes=rec([route(min_income_usd_month=2100, leads_to_pr=False)])))
        text = table(rows(content, self.stored))
        self.assertIn("| Country | Fact | On file | Read now | Date, tier | Link |", text)
        self.assertIn(f"| Alphaland | pr_years | 5 | 4 | 2026-12, A | {LINK} |", text)
        self.assertIn(f"| Alphaland | naturalization_years | the same, read 2026-01 | 5 | 2026-12, A | {LINK} |", text)
        self.assertIn("work_permit, min_income_usd_month 2100, leads_to_pr no", text)
        self.assertIn(f"- AA.pr_years: A \\| B {LINK}", text)
        self.assertEqual(sum(line.startswith("| Alphaland") for line in text.splitlines()), 3)

    def test_everything_that_is_published_is_shown(self):
        self.stored.countries["AA"]["facts"].pop("pr_years", None)
        for date, tier in (("2026-12", "A"), ("2026-11", "B")):
            content = self.build(country_facts(pr_years=rec(4, date, tier)))[0]
            self.assertIn(f"| {date}, {tier} |", table(rows(content, self.stored)))
        grant = self.build(None, {"scholarships": [scheme(key="n", date="2026-12")]})[0]
        self.assertIn("| 2026-12, A |", table(rows(grant, self.stored)))

    def test_a_text_cannot_hide_an_address_behind_words(self):
        content = self.build(country_facts(pr_years=rec(4, source=f"Law, {LINK} [official page](https://odd.example/x)")))[0]
        self.assertNotIn("](", table(rows(content, self.stored)))

    def test_a_changed_scholarship_shows_what_changed(self):
        content, _ = self.build(None, {"scholarships": [scheme(conditions="A good degree.")]})
        line = next(x for x in table(rows(content, self.stored)).splitlines() if "Beta Full" in x)
        old, new = line.split(" | ")[2:4]
        self.assertEqual(old, "conditions: A first degree.")
        self.assertIn("conditions: A good degree.", new)
        self.assertIn("funding: full", new)

    def test_the_title_has_the_number_and_the_id_only(self):
        content, _ = self.build(country_facts(pr_years=rec(4)))
        self.assertEqual(title(content), f"Updated facts: 1 ({content_id(content)})")

    def test_the_issue_link_holds_the_content(self):
        content, _ = self.build(country_facts(pr_years=rec(4)))
        link, rest = issue_link(content, "o/r")
        self.assertIsNone(rest)
        parts = urllib.parse.urlsplit(link)
        fields = dict(urllib.parse.parse_qsl(parts.query))
        self.assertEqual((parts.netloc, parts.path), ("github.com", "/o/r/issues/new"))
        self.assertEqual(set(fields), {"template", "title", "facts"})
        self.assertEqual((fields["template"], fields["title"]), ("facts.yml", title(content)))
        self.assertEqual(json.loads(fields["facts"]), content)

    def test_a_long_link_leaves_the_content_for_a_file(self):
        content, _ = self.build(None, {"scholarships": [scheme(key=f"n{i}", conditions="long " * 100) for i in range(15)]})
        link, rest = issue_link(content, "o/r")
        self.assertEqual(json.loads(rest), content)
        self.assertEqual(set(dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(link).query))), {"template", "title"})

    def test_what_is_private(self):
        full = {"budget_usd": 1800, "rent_now_usd": 950, "monthly_income_usd": 3725, "savings_usd": 14250.75,
                "income_band_max": None, "savings_band_max": None}
        root = pathlib.Path("relocation-plan")
        self.assertEqual(set(private_values(root / "mona", full)), {"mona", "1800", "950", "3725", "14250"})
        self.assertEqual(set(private_values(root / "me", dict(full, income_band_max=5000, savings_band_max=50000))),
                         {"1800", "950"})
        self.assertEqual(set(private_values(root / "mona-hassan-al", {})), {"mona hassan al", "mona", "hassan"})
        # 0 and small numbers are in every text, and the plan folder of an old version has nobody's name.
        self.assertEqual(private_values(root, {"budget_usd": 0, "savings_usd": 20, "monthly_income_usd": "x"}), ())
        self.assertEqual(private_values(root / "me", ["odd"]), ())

    def test_a_name_of_two_words_is_found_however_it_is_joined(self):
        private = private_values(pathlib.Path("x/al-bo"), {})
        for text, stays in (("by Al Bo", False), ("by al-bo", False), ("al is", True)):
            content, _ = self.build(country_facts(pr_years=rec(4, source=f"{text} {LINK}")), private=private)
            self.assertEqual(bool(self.names(content)), stays, text)


class CheckTest(ContributeCase):
    def setUp(self):
        super().setUp()
        self.good, _ = self.build(country_facts(pr_years=rec(4), residence_routes=rec([route(min_age=21)])),
                                  {"countries": {"AA": {"facts": {"work_hours": rec(33)}}}, "scholarships": [scheme(key="n")]})

    def problems(self, change):
        content = copy.deepcopy(self.good)
        content = change(content) or content
        return check_contribution(content, self.stored, TODAY)

    def test_the_good_one_is_good(self):
        self.assertEqual(self.problems(lambda c: None), [])

    def test_a_bad_contribution_is_refused_with_the_reason(self):
        def fact(**changes):
            return lambda c: c["countries"]["AA"]["facts"]["pr_years"].update(changes)

        def grant(**changes):
            return lambda c: c["scholarships"][0].update(changes)

        def routes(*value):
            return lambda c: c["countries"]["AA"]["facts"]["residence_routes"].update(value=list(value))

        bare = {k: v for k, v in route().items() if k != "excluded_nationalities"}
        many = {f"k{i}": rec(4) for i in range(201)}
        cases = {
            "format": lambda c: c.update(format=2),
            "extra": lambda c: c.update(extra={}),
            "ZZ": lambda c: c["countries"].update(ZZ={"facts": {"pr_years": rec(4)}}),
            "AA.cpi": lambda c: c["countries"]["AA"]["facts"].update(cpi=rec(60)),
            "AA.equal_treatment": lambda c: c["study"]["AA"]["facts"].update(equal_treatment=rec(None)),
            "whole number": fact(value="4"),
            "tier": fact(tier="C"),
            "future": fact(date="2027-02"),
            "date": fact(date="2026-13"),
            "https": fact(source="the law"),
            "https link": fact(source="http://example.gov"),
            "one line": fact(source=f"a\nb {LINK}"),
            "control": fact(source=f"a\x07b {LINK}"),
            "control character": fact(source=f"a\u202eb {LINK}"),
            "'<'": fact(source=f"<img src=x> {LINK}"),
            "1500": fact(source=LINK + "x" * 1500),
            "600": grant(conditions="x" * 601),
            "excluded_nationalities": routes(route()),
            "unknown part note": routes(dict(bare, note="x")),
            "below 0": routes(dict(bare, min_funds_usd=-1)),
            "twice": routes(bare, bare),
            "unknown part extra": fact(extra=1),
            "unknown part whatever": grant(whatever=1),
            "link": grant(link="javascript:alert(1)"),
            "200 facts": lambda c: c["countries"]["AA"].update(facts=many),
            "64 KB": lambda c: c["scholarships"].extend(scheme(key=f"n{i}", conditions="x" * 590) for i in range(120)),
            "nothing": lambda c: c.update(countries={}, study={}, scholarships=[]),
            "object": lambda c: ["a list"],
        }
        for reason, change in cases.items():
            with self.subTest(reason=reason):
                self.assertIn(reason, "\n".join(self.problems(change)))

    def test_a_link_needs_an_ordinary_website(self):
        for link in ("https://example.gov\uff1a80/x", "https://user@example.gov/x", "https://ex\u0430mple.gov/x", "https://localhost/x",
                     "https://example.gov:99999/x", "https://example.gov:8080/x"):
            with self.subTest(link=link):
                content = {"format": 1, "countries": country_facts(pr_years=rec(4, source=f"Law, {link}"))["countries"],
                           "study": {}, "scholarships": []}
                self.assertTrue(check_contribution(content, self.stored, TODAY))
                second = {**content, "countries": country_facts(pr_years=rec(4, source=f"Law, {LINK} and {link}"))["countries"]}
                self.assertTrue(check_contribution(second, self.stored, TODAY))
                grant = {**content, "countries": {}, "scholarships": [scheme(key="n", link=link)]}
                self.assertTrue(check_contribution(grant, self.stored, TODAY))

    def test_months_of_a_scholarship_are_whole(self):
        grant = {"format": 1, "countries": {}, "study": {}, "scholarships": [scheme(key="n", closes_before_start=1.5)]}
        self.assertIn("closes_before_start", " ".join(check_contribution(grant, self.stored, TODAY)))

    def test_hostile_shapes_are_problems_and_no_crash(self):
        def fact(value):
            return lambda c: c["countries"]["AA"]["facts"]["pr_years"].update(value=value)

        def set_part(name, value):
            return lambda c: c.update({name: value})

        teaching = {"bachelor": [{"language": ["en"], "offer": {}, "low": 1, "high": 2}], "master": []}
        cases = [fact(float("nan")), fact(float("inf")), fact(10 ** 400), fact([[]]), fact("\ud800"),
                 set_part("countries", []), set_part("countries", {"AA": None}), set_part("countries", {"AA": {"facts": []}}),
                 set_part("study", {"AA": {"facts": {"teaching": rec(teaching)}}}), set_part("scholarships", {}),
                 set_part("scholarships", [None]), set_part("scholarships", [scheme(key=["a"])]),
                 set_part("scholarships", [scheme(hosts=[{}])]), set_part("scholarships", [scheme(levels=[[]])]),
                 set_part("scholarships", [scheme(open_to={"groups": None, "add": [], "except": [], "by": "passport"})]),
                 set_part("scholarships", [scheme(places=float("nan"))])]
        for i, change in enumerate(cases):
            with self.subTest(i=i):
                self.assertTrue(self.problems(change))


class CountryFactsTest(ContributeCase):
    def check(self, found):
        return "\n".join(validate_country_facts(found, self.stored.countries, self.stored.languages))

    def test_a_good_file_and_each_problem(self):
        self.assertEqual(self.check(country_facts(pr_years=rec(4), climate=rec(["cold"]))), "")
        self.assertIn("ZZ", self.check(country_facts("ZZ", pr_years=rec(4))))
        self.assertIn("AA.nonsense", self.check(country_facts(nonsense=rec(4))))
        self.assertIn("AA.pr_years", self.check(country_facts(pr_years=rec("4"))))
        for bad in ([], {"AA": {}}, {"countries": []}, {"countries": {"AA": []}}, {"countries": {"AA": {"facts": 3}}},
                    {"countries": {"AA": {"facts": {"pr_years": 4}}}}):
            self.assertIn("country-facts.json", self.check(bad))


if __name__ == "__main__":
    unittest.main()
