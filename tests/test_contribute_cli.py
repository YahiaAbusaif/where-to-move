"""The command `contribute`: what it shows, what it writes and what it refuses to send."""

import json
import re
import unittest
import urllib.parse

from tests.test_cli import CliCase, known
from wtm.contribute import content_id


class ContributeCliTest(CliCase):
    FACT = {"value": 4, "date": "2026-12", "source": "Law, https://example.gov/law", "tier": "A"}
    PRIVATE = ("mona", "14250", "3725", "1835", "Private")

    def contribute(self, *args, facts=None, folder="Mona"):
        """The command in the folder of an invented person whose answers are all private."""
        self.person = self.ws / folder
        self.person.mkdir(exist_ok=True)
        (self.person / "answers.json").write_text(json.dumps(known(
            monthly_income_usd=3725, savings_usd=14250, budget_usd=1835, job="Private job")), encoding="utf-8")
        (self.person / "facts.md").write_text("Private: wants BB", encoding="utf-8")
        if facts is not None:
            (self.person / "country-facts.json").write_text(
                facts if isinstance(facts, str) else json.dumps({"countries": facts}), encoding="utf-8")
        p = self.run_cli("contribute", str(self.person), *args)
        self.assertNotIn("Traceback", p.stderr)
        return p

    def shown(self, **facts):
        """The id printed after the table of some facts of AA."""
        p = self.contribute(facts={"AA": {"facts": facts or {"pr_years": self.FACT}}})
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return re.search(r"\b[0-9a-f]{12}\b", p.stdout).group(), p.stdout

    def test_contribute_shows_the_table_and_the_id(self):
        number, out = self.shown(pr_years=self.FACT, naturalization_years=dict(self.FACT, source="asks 14,250, https://e.org"))
        self.assertIn("| Country | Fact | On file | Read now | Date, tier | Link |", out)
        self.assertIn("| Alphaland | pr_years | 5 | 4 | 2026-12, A | https://example.gov/law |", out)
        self.assertRegex(out, "AA.naturalization_years: its text repeats")
        content = json.loads((self.person / "contribution.json").read_text(encoding="utf-8"))
        self.assertEqual(content["countries"], {"AA": {"facts": {"pr_years": self.FACT}}})
        self.assertFalse((self.person / "contributed.json").exists())
        for text in (out, json.dumps(content)):
            for private in self.PRIVATE:
                self.assertNotIn(private.lower(), text.lower().replace(str(self.person).lower(), ""))

    def test_nothing_new_says_so_and_leaves_no_file(self):
        self.shown()
        p = self.contribute(facts={"AA": {"facts": {"pr_years": dict(self.FACT, value=5, date="2026-02")}}})
        self.assertEqual(p.returncode, 0)
        self.assertIn("Nothing to send", p.stdout)
        self.assertFalse((self.person / "contribution.json").exists())
        (self.person / "country-facts.json").unlink()
        self.assertIn("Nothing to send", self.contribute().stdout)

    def test_a_country_that_is_left_out_is_gone_and_a_typo_is_named(self):
        facts = {"AA": {"facts": {"pr_years": self.FACT}}, "BB": {"facts": {"pr_years": self.FACT}}}
        out = self.contribute("--leave-out", "bb", facts=facts).stdout
        self.assertIn("Alphaland", out)
        self.assertNotIn("Betaland", out)
        p = self.contribute("--leave-out", "BX")
        self.assertEqual(p.returncode, 1)
        self.assertIn("BX", p.stdout)
        self.assertFalse((self.person / "contribution.json").exists())

    def test_a_changed_file_is_not_sent(self):
        number, _ = self.shown()
        path = self.person / "contribution.json"
        path.write_text(path.read_text(encoding="utf-8").replace('"value": 4', '"value": 3'), encoding="utf-8")
        p = self.contribute("--issue", number)
        self.assertEqual(p.returncode, 1)
        self.assertIn("is not what was shown", p.stdout)
        self.assertNotIn("https://", p.stdout)
        path.unlink()
        self.assertEqual(self.contribute("--issue", number).returncode, 1)

    def test_leaving_out_while_sending_is_refused(self):
        number, _ = self.shown()
        p = self.contribute("--leave-out", "BB", "--issue", number)
        self.assertEqual(p.returncode, 1)
        self.assertNotIn("https://", p.stdout)

    def test_a_file_with_something_private_is_not_sent_even_with_its_own_id(self):
        self.shown()
        path = self.person / "contribution.json"
        content = json.loads(path.read_text(encoding="utf-8"))
        content["countries"]["AA"]["facts"]["pr_years"]["source"] += " for Mona"
        path.write_text(json.dumps(content), encoding="utf-8")
        p = self.contribute("--issue", content_id(content))
        self.assertEqual(p.returncode, 1)
        self.assertNotIn("https://", p.stdout)

    def test_a_text_with_their_country_is_neither_offered_nor_sent(self):
        home = "Betaland"
        text = f"3 years for {home}, https://example.gov/law"
        p = self.contribute(facts={"AA": {"facts": {"pr_years": dict(self.FACT, source=text)}}})
        self.assertIn("Nothing to send", p.stdout)
        self.assertNotIn(home, p.stdout)
        self.shown()
        path = self.person / "contribution.json"
        content = json.loads(path.read_text(encoding="utf-8"))
        content["countries"]["AA"]["facts"]["pr_years"]["source"] = text
        path.write_text(json.dumps(content), encoding="utf-8")
        self.assertEqual(self.contribute("--issue", content_id(content)).returncode, 1)

    def test_the_issue_link_holds_the_content_and_nothing_else(self):
        number, _ = self.shown()
        p = self.contribute("--issue", number, "--repo", "some/repo")
        self.assertEqual(p.returncode, 0, p.stdout)
        link = re.search(r"https://github\.com/some/repo/issues/new\S+", p.stdout).group()
        for private in self.PRIVATE:
            self.assertNotIn(private.lower(), urllib.parse.unquote(link).lower())
        sent = json.loads((self.person / "contributed.json").read_text(encoding="utf-8"))
        self.assertEqual([(s["id"], s["how"], s["date"]) for s in sent], [(number, "issue", "2026-12-21")])
        self.assertIn("Nothing to send", self.contribute().stdout)

    def test_a_long_contribution_goes_to_a_file(self):
        long = dict(self.FACT, source="https://example.gov/law " + "word " * 280)
        number, _ = self.shown(**{k: dict(long, value=v) for k, v in {
            "pr_years": 4, "naturalization_years": 9, "dual_citizenship": "no", "foreign_property": "no",
            "business_without_partner": False}.items()})
        p = self.contribute("--issue", number)
        self.assertIn("contribution-issue.txt", p.stdout)
        text = (self.person / "contribution-issue.txt").read_text(encoding="utf-8")
        self.assertEqual(content_id(json.loads(text)), number)
        self.assertNotIn("facts=", p.stdout)

    def test_broken_fact_files_are_named(self):
        for facts, reason in (("{", "country-facts.json is not valid JSON"),
                              ({"AA": {"facts": {"pr_years": dict(self.FACT, value="4")}}}, "AA.pr_years"),
                              ({"ZZ": {"facts": {}}}, "ZZ"), ("[]", "country-facts.json")):
            p = self.contribute(facts=facts)
            self.assertEqual(p.returncode, 1, facts)
            self.assertIn(reason, p.stdout)
        p = self.contribute("--repo", "https://github.com/a/b", facts={})
        self.assertEqual(p.returncode, 1)

    def test_no_answers_file_is_fine_and_a_broken_one_is_not(self):
        folder = self.ws / "me"
        folder.mkdir()
        (folder / "country-facts.json").write_text(json.dumps({"countries": {"AA": {"facts": {"pr_years": self.FACT}}}}),
                                                   encoding="utf-8")
        self.assertIn("pr_years", self.run_cli("contribute", str(folder)).stdout)
        (folder / "answers.json").write_text("{", encoding="utf-8")
        self.assertEqual(self.run_cli("contribute", str(folder)).returncode, 1)
        self.assertEqual(self.run_cli("contribute", str(self.ws / "nobody")).returncode, 1)

    def test_study_facts_are_sent_too(self):
        self.add_study_files()
        (self.ws / "me").mkdir()
        (self.ws / "me" / "study-facts.json").write_text(json.dumps(
            {"countries": {"AA": {"facts": {"work_hours": dict(self.FACT, value=25)}}}}), encoding="utf-8")
        self.assertIn("| Alphaland | work_hours | 10 | 25 |", self.run_cli("contribute", str(self.ws / "me")).stdout)


if __name__ == "__main__":
    unittest.main()
