"""Checks on the shipped data and the texts that describe it."""

import collections
import datetime
import json
import re
import unittest
from types import SimpleNamespace

from tests import helpers
from tools import common
from wtm import data, knockouts, visa
from wtm.compare import comparison_md
from wtm.constants import CATEGORY_FACTS, CATEGORY_KEYS, FAITHS, STUDY_SPECS
from wtm.explain import explain_md
from wtm.home import FEW, LEAVING, compared, home_numbers, homicide_fail, reference
from wtm.persona import build_answers
from wtm.rank import _ranking_md, rank
from wtm.scoring import SERVICE_FACTS, living_cost, make_context, score_category
from wtm.study import eligible, open_schemes
from wtm.study_data import validate_study
from wtm.validate import validate_answers
from wtm.weights import propose_weights

SOURCES = helpers.SKILL_DIR / "data" / "SOURCES.md"
SKILL = helpers.SKILL_DIR / "SKILL.md"
README = helpers.REPO / "README.md"
MANIFESTS = helpers.REPO / ".claude-plugin"
PERSONA_DIR = helpers.FIXTURES / "personas"
# Written by hand as a full setup, and without any key newer than the first release.
# One invented person with two ways of living.
LIFESTYLES = ("comfort_remote", "saver_remote")
FULL_PERSONAS = ("remote_dev", "family_job_seeker", "retiree_short_visits")
# What a quick start stores after `persona` ran, one per profile.
QUICK_PERSONAS = {"student": "early_career", "family_quick": "family", "retired_quick": "retired",
                  "remote_quick": "remote_worker"}
PERSONA_NAMES = FULL_PERSONAS + tuple(QUICK_PERSONAS)


class RealDataTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        doc, cls.languages = common.load_data(common.DATA_DIR)
        cls.countries = doc["countries"]
        cls.agreements = data.load_free_movement(common.DATA_DIR / "free-movement.json")

    def context(self):
        helpers.need_visa_table()
        matrix = visa.load_visa_matrix(common.DATA_DIR / "visa-matrix.csv")
        matrix_date = data.load_json(common.DATA_DIR / "visa-matrix.meta.json")["date"]
        return make_context(self.countries, self.languages, matrix, datetime.date(2026, 12, 23),
                            matrix_date, self.agreements,
                            visa.load_visa_days(common.DATA_DIR / "visa-matrix.csv"))

    def test_real_data_validates(self):
        self.assertEqual(data.validate(self.countries, self.languages), [])

    def test_study_facts(self):
        study = data.load_json(common.DATA_DIR / "study.json")["countries"]
        self.assertEqual(validate_study({"countries": study}, [], {}, {}, self.countries, self.languages), [])
        known = {key: {code for code, c in study.items() if c["facts"][key]["value"] is not None} for key in STUDY_SPECS}
        for code, country in study.items():
            for key, record in country["facts"].items():
                self.assertIn("https://", record["source"], f"{code}.{key}")
        self.assertGreaterEqual(len(study), 78)
        self.assertGreaterEqual(len(known["teaching"]), 72)
        # Nobody picks a country at war to study in.
        self.assertFalse({"IR", "SY", "IQ", "CM", "ET", "LB"} & set(study))
        for key in ("work_hours", "stay_after_months", "degree_years"):
            self.assertGreaterEqual(len(known[key]), 60, key)
        free = "AT BE BG HR CY CZ DK EE FI FR DE GR HU IS IT LV LT MT NL NO PL PT RO SK SI ES SE".split()
        self.assertLessEqual(set(free), known["equal_treatment"])

    def test_study_facts_read_by_hand(self):
        study = {code: {k: r["value"] for k, r in c["facts"].items()}
                 for code, c in data.load_json(common.DATA_DIR / "study.json")["countries"].items()}
        self.assertEqual((study["DE"]["work_hours"], study["DE"]["stay_after_months"]["master"]), (20, 18))
        swedish = study["SE"]["equal_treatment"]
        self.assertIn("DE", swedish["passports"])
        self.assertEqual({e["high"] for e in swedish["teaching"]["master"]}, {0})
        czech = {e["language"]: e for e in study["CZ"]["teaching"]["master"]}
        self.assertEqual(czech["cs"]["high"], 0)
        self.assertGreater(czech["en"]["high"], 0)
        self.assertEqual(study["GB"]["stay_after_months"], {"bachelor": 18, "master": 18})
        self.assertEqual((study["AU"]["stay_after_months"]["master"], study["CN"]["stay_after_months"]["master"]), (24, 0))

    def test_scholarship_schemes(self):
        schemes = data.load_json(common.DATA_DIR / "scholarships.json")
        groups = data.load_json(common.DATA_DIR / "country-groups.json")
        study = data.load_json(common.DATA_DIR / "study.json")["countries"]
        self.assertEqual(validate_study({}, schemes, {}, groups, self.countries, self.languages), [])
        self.assertGreaterEqual(len(schemes), 40)
        self.assertEqual(len({s["key"] for s in schemes}), len(schemes))
        self.assertEqual(len({s["name"] for s in schemes}), len(schemes))
        for scheme in schemes:
            if scheme["hosts"] != "many":
                self.assertLessEqual(set(scheme["hosts"]), set(study), scheme["key"])
        self.assertEqual({g for s in schemes for g in s["open_to"]["groups"]} - {"all"}, set(groups))
        for passport in ("KE", "BD", "VN", "MX", "JO"):
            person = {"nationalities": [passport], "current_country": passport}
            self.assertTrue([s for s in schemes if s["funding"] == "full" and eligible(s, person, groups)], passport)

    def test_university_level(self):
        path = common.DATA_DIR / "universities.json"
        doc = data.load_json(path)
        self.assertEqual(validate_study({}, [], doc, {}, self.countries, self.languages), [])
        rows = doc["universities"]
        self.assertGreaterEqual(len(rows), 2500)
        self.assertLess(path.stat().st_size, 400_000)
        counts = collections.Counter(row[1] for row in rows)
        self.assertEqual(sum(1 for n in counts.values() if n >= 3), 78)
        self.assertEqual({code: counts[code] for code in ("HK", "MO", "TR", "EG")}, {"HK": 7, "MO": 4, "TR": 91, "EG": 28})
        for i, area in enumerate(doc["areas"], 2):
            self.assertGreater(sum(1 for row in rows if row[i] is not None), 400, area)

    def test_free_movement_validates(self):
        self.assertEqual(data.validate_free_movement(self.agreements, self.countries), [])

    def test_quality_floor_adds_fourteen(self):
        out = dict(knockouts.proposed_exclusions(self.countries))
        self.assertEqual(len(out), 38)
        floor = sorted(c for c, r in out.items() if r.startswith("lowest fifth"))
        self.assertEqual(floor, "AO BI CF CG CM ER GN GW MZ NE SS TD TG ZW".split())

    def test_italian_remote_worker_keeps_the_eu(self):
        answers = data.load_json(PERSONA_DIR / "remote_dev.json")
        answers.update(nationalities=["IT"], current_country="IT")
        flags = {r.code: r.flags for r in rank(answers, propose_weights(answers)[0], self.context()).ranked}
        for code in ("DE", "FR", "NL"):
            self.assertIn("free-movement", flags.get(code, []), code)

    def test_liechtenstein_is_not_open_to_eu_citizens(self):
        self.assertFalse(visa.may_live_in(self.agreements, ["IT"], "LI"))
        self.assertTrue(visa.may_live_in(self.agreements, ["LI"], "AT"))

    def test_every_country_has_every_researched_key(self):
        missing = {code: sorted(common.RESEARCHED_KEYS - set(c.get("facts", {})))
                   for code, c in self.countries.items()}
        self.assertEqual({k: v for k, v in missing.items() if v}, {})

    def test_naturalization_facts_read_on_the_law(self):
        for code, key, value in (
                ("EG", "dual_citizenship", "yes"), ("MX", "dual_citizenship", "no"),
                ("BJ", "naturalization_years", 5), ("SB", "naturalization_years", 10),
                ("GA", "naturalization_years", None)):
            with self.subTest((code, key)):
                self.assertEqual(data.fact(self.countries[code], key), value)
        # Only exceptional people or family keep their old citizenship in these five.
        self.assertEqual({data.fact(self.countries[c], "dual_citizenship") for c in "AE GE KR TW VN".split()}, {"no"})

    def test_dual_citizenship_sources_say_what_was_not_read(self):
        source = {c: self.countries[c]["facts"]["dual_citizenship"]["source"] for c in ("CL", "CR")}
        for part in ("DS 5142", "not read", "GLOBALCIT v3.1 says no"):
            self.assertIn(part, source["CL"])
        self.assertRegex(source["CR"], "search excerpt[^.]*Spain")

    def test_unsure_naturalization_facts_say_so(self):
        says_so = re.compile(r"not settled|GLOBALCIT v3\.1 (says|gives)", re.I)
        bad = [f"{code}.{key}" for code, c in self.countries.items()
               for key in ("naturalization_years", "dual_citizenship")
               if c["facts"][key]["tier"] == "C" and not says_so.search(c["facts"][key]["source"])]
        self.assertEqual(bad, [])

    def test_sure_naturalization_facts_do_not_call_themselves_open(self):
        open_words = re.compile(r"unsettled|to verify|general knowledge|conflict|does not say", re.I)
        bad = [f"{code}.{key}" for code, c in self.countries.items()
               for key in ("naturalization_years", "dual_citizenship")
               if c["facts"][key]["tier"] != "C" and open_words.search(c["facts"][key]["source"])]
        self.assertEqual(bad, [])

    def test_new_statistics_cover_most_countries(self):
        least = {"voice_score": 195, "out_of_pocket_pct": 190, "equal_law_index": 170,
                 "coldest_month_c": 175, "hottest_month_c": 175, "housing_level": 150}
        for key, count in least.items():
            with self.subTest(key):
                self.assertGreaterEqual(
                    sum(key in c.get("facts", {}) for c in self.countries.values()), count)

    def test_price_levels_count_the_united_states_as_100(self):
        known = {code: c["facts"]["price_levels"]["value"] for code, c in self.countries.items()
                 if "price_levels" in c["facts"]}
        self.assertGreaterEqual(len(known), 150)
        self.assertEqual(known["US"], {"food": 100, "eating_out": 100, "transport": 100})

    def test_every_country_has_religion_shares(self):
        self.assertEqual([c for c, v in self.countries.items()
                          if "religion_shares" not in v.get("facts", {})], [])

    def test_family_citizenship_rules(self):
        allowed = {"citizenship_by_birth": {"yes", "conditional", "no"},
                   "children_follow": {"yes", "later", "no", None}}
        for code, c in self.countries.items():
            with self.subTest(code):
                for key, values in allowed.items():
                    self.assertIn(data.fact(c, key), values, key)
                spouse = data.fact(c, "spouse_follows")
                if spouse is not None:
                    self.assertEqual(sorted(spouse), ["husband", "wife"])
                    self.assertLessEqual(set(spouse.values()), {"with_you", "later", "no"})
                for key in ("children_follow", "spouse_follows"):
                    record = c["facts"][key]
                    if record["value"] is None:
                        self.assertEqual(record["tier"], "C", key)
                        self.assertTrue(record["source"].startswith("Not settled:"), key)

        def value(code, key):
            return data.fact(self.countries[code], key)

        self.assertEqual(value("EG", "spouse_follows"), {"wife": "with_you", "husband": "no"})
        self.assertEqual(value("US", "children_follow"), "yes")
        self.assertEqual(value("SE", "children_follow"), "later")
        self.assertEqual(value("BR", "citizenship_by_birth"), "yes")
        self.assertEqual(value("PT", "citizenship_by_birth"), "conditional")
        # Counts in 2026-12, not asserted because research can change them:
        # birth: 38 yes, 18 conditional, 143 no
        # children: 143 yes, 38 later, 16 no, 2 not settled
        # wife: 50 with_you, 130 later, 18 no, 1 not settled
        # husband: 23 with_you, 126 later, 49 no, 1 not settled

    def majority_faith(self, country):
        shares = country["facts"]["religion_shares"]["value"]
        return next((f for f in FAITHS if shares.get(f, 0) >= 0.5), None)

    def test_majority_practice_is_known_exactly_where_a_faith_holds_half(self):
        bad = [code for code, c in self.countries.items()
               if (data.fact(c, "majority_practice_restricted") is None) != (self.majority_faith(c) is None)]
        self.assertEqual(bad, [])

    def test_majority_and_minority_faith_differ_where_majority_worship_is_free(self):
        ctx = self.context()
        base = data.load_json(PERSONA_DIR / "remote_dev.json")
        base["preferences"]["religion_env"] = "practise_freely"
        high = [(code, c, self.majority_faith(c)) for code, c in self.countries.items()
                if data.fact(c, "religious_restrictions") == "high" and self.majority_faith(c)]
        self.assertTrue(high)
        for code, c, majority in high:
            scores = {faith: score_category("religion", code, c, dict(base, religion=faith), ctx)
                      for faith in FAITHS}
            own = scores.pop(majority)
            with self.subTest(code):
                self.assertLessEqual(max(scores.values()), 3)
                if data.fact(c, "majority_practice_restricted"):
                    self.assertLessEqual(own, 3)
                else:
                    self.assertGreater(own, 3)

    def test_no_numbeo_or_heritage_sources(self):
        bad = [f"{code}.{key}" for code, c in self.countries.items()
               for key, record in c.get("facts", {}).items()
               if re.search(r"numbeo|heritage (foundation|index)|heritage\.org|index of economic freedom",
                            record["source"], re.I)]
        self.assertEqual(bad, [])

    def test_general_knowledge_is_tier_c(self):
        bad = [f"{code}.{key}" for code, c in self.countries.items()
               for key in ("climate", "coast", "mountains", "conflict_risk")
               if "general knowledge" in c["facts"][key]["source"].lower() and c["facts"][key]["tier"] != "C"]
        self.assertEqual(bad, [])

    def test_mountains_follow_the_highest_point(self):
        bad = []
        for code, c in self.countries.items():
            record = c["facts"]["mountains"]
            m = re.search(r"highest point ([\d,]+) m$", record["source"])
            if not m or record["value"] != (int(m.group(1).replace(",", "")) > 1500) or record["tier"] != "C":
                bad.append(code)
        self.assertEqual(bad, [])

    def test_direct_grants_store_zero_only_when_open_to_ordinary_applicants(self):
        zeros = sorted(c for c, v in self.countries.items() if data.fact(v, "pr_years") == 0)
        self.assertEqual(zeros, ["AU", "CA", "NZ", "US", "UY"])

    def test_corrected_languages_and_routes(self):
        spoken = {(c, x["code"]): x for c in ("US", "IL", "SS") for x in data.fact(self.countries[c], "languages")}
        self.assertTrue(spoken["US", "en"]["official"])
        self.assertFalse(spoken["IL", "ar"]["official"])
        self.assertEqual(spoken["SS", "en"]["share"], 0.15)
        route = {(c, r["type"]): r for c in ("LS", "ID") for r in data.fact(self.countries[c], "residence_routes")}
        self.assertIsNone(route["LS", "investor"]["min_income_usd_month"])
        self.assertEqual(route["ID", "retirement"]["min_income_usd_month"], 3000)
        self.assertEqual(route["ID", "retirement"]["min_age"], 55)

    def test_sources_md_names_every_source(self):
        rows = "\n".join(line for line in SOURCES.read_text(encoding="utf-8").splitlines()
                         if line.startswith("|"))
        for name in ("World Bank", "Our World in Data", "UNODC", "Transparency International",
                     "OECD", "Wikidata", "Glottolog", "Pew", "Wikipedia", "UCDP",
                     "European Commission", "Visa Atlas"):
            self.assertIn(name, rows)

    def test_top_money_bands_keep_every_route(self):
        text = (helpers.SKILL_DIR / "references" / "intake-questions.md").read_text(encoding="utf-8")
        routes = [r for c in self.countries.values() for r in data.fact(c, "residence_routes")]
        kuwait = [r for r in data.fact(self.countries["KW"], "residence_routes")
                  if r["type"] == "investor"][0]
        for floor, key, thresholds in (
            (3000000, "savings", ("min_funds_usd", "min_investment_usd")),
            (45000, "income", ("min_income_usd_month",)),
        ):
            ceiling = int(re.search(rf"\b{floor} / (\d+)\.", text).group(1))
            self.assertGreater(ceiling, max(r[k] or 0 for r in routes for k in thresholds))
            if key == "savings":
                self.assertGreater(kuwait["min_investment_usd"], floor)
                answers = {"nationalities": ["BR"], "income_source": "remote_job",
                           "savings_usd": floor, "savings_band_max": ceiling}
                self.assertEqual(knockouts._route_result(kuwait, answers), "near")

    def test_a_scheme_that_asks_to_go_home_is_marked(self):
        """The duty stands in the conditions, the mark is what the ranking shows."""
        schemes = data.load_json(common.DATA_DIR / "scholarships.json")
        marked = {s["key"] for s in schemes if s.get("return_home")}
        duty = re.compile(r"(must|agree to|expected to|commit to) (return|leave)|commit to returning", re.I)
        self.assertEqual({s["key"] for s in schemes if duty.search(s["conditions"])} - marked, set())
        self.assertLessEqual({"chevening", "commonwealth-masters", "commonwealth-shared", "australia-awards",
                              "fundacion-carolina-postgraduate", "gcub-international-mobility"}, marked)

    def test_schemes_follow_their_own_conditions(self):
        """Cases the first review found: each person is refused by a sentence of the scheme."""
        schemes = {s["key"]: s for s in data.load_json(common.DATA_DIR / "scholarships.json")}
        groups = data.load_json(common.DATA_DIR / "country-groups.json")

        def counts(key, passports, home, degree="master", **more):
            study = {"degree": degree, "funding": "partial", "field_area": more.pop("area", "maths_computing")}
            person = dict({"nationalities": passports, "current_country": home, "study": study}, **more)
            ctx = SimpleNamespace(schemes=[schemes[key]], groups=groups)
            return bool(open_schemes(person, ctx))
        ireland = "government-of-ireland-international-education"
        self.assertTrue(counts(ireland, ["JO"], "JO"))
        self.assertFalse(counts(ireland, ["BY", "DE"], "JO"))
        self.assertFalse(counts("poland-my-first-choice-nawa", ["NG"], "JP"))
        self.assertTrue(counts("poland-my-first-choice-nawa", ["JP"], "MX"))
        self.assertFalse(counts("fao-hungarian-government", ["KE"], "DE", area="life_earth"))
        self.assertFalse(counts("italian-government-maeci", ["VN"], "VN", "bachelor"))
        self.assertFalse(counts("estonian-degree-scholarship", ["GE"], "GE", "bachelor"))
        for key in ("beijing-government", "chinese-government-scholarship", "shanghai-government", "global-korea",
                    "turkiye-scholarships", "brunei-government"):
            self.assertTrue(counts(key, ["VN"], "VN", "bachelor", age_band="under_30"), key)
            self.assertFalse(counts(key, ["VN"], "VN", "bachelor", age_band="30_44"), key)
        self.assertTrue(counts("beijing-government", ["VN"], "VN", age_band="30_44"))
        full = [s for s in schemes.values() if s["funding"] == "full" and s["hosts"] != "many"]
        self.assertEqual([s["key"] for s in full if not re.search(r"tuition|fee", s["covers"], re.I)], [])

    def test_manaaki_offers_a_bachelors_only_where_its_page_does(self):
        schemes = [s for s in data.load_json(common.DATA_DIR / "scholarships.json") if s["key"].startswith("manaaki")]
        open_to = {level: {c for s in schemes if level in s["levels"] for c in s["open_to"]["add"]}
                   for level in ("bachelor", "master")}
        self.assertLessEqual({"TL", "WS", "TO", "KI", "PG"}, open_to["bachelor"])
        self.assertFalse(open_to["bachelor"] & {"VN", "ID", "PH", "NP", "FJ"})
        self.assertLessEqual({"VN", "ID", "PH", "NP", "FJ", "TL", "WS"}, open_to["master"])

    def test_version(self):
        with open(MANIFESTS / "plugin.json", encoding="utf-8") as f:
            self.assertEqual(json.load(f)["version"], "0.9.0")

    def test_no_seed_coverage_text(self):
        for path in (README, SKILL):
            self.assertNotIn("8 countries", path.read_text(encoding="utf-8"), path.name)

    def test_known_gaps_match_the_data(self):
        text = SOURCES.read_text(encoding="utf-8")
        self.assertIn("## Known gaps", text)
        section = text.split("## Known gaps", 1)[1].split("\n## ", 1)[0]
        listed = {key: codes.split() for key, codes in
                  re.findall(r"^- `(\w+)`: (.+)$", section, re.M)}
        expected = {key: sorted(code for code, c in self.countries.items()
                                if key not in c.get("facts", {})) or ["none"]
                    for key in common.IMPORTED_KEYS}
        self.assertEqual(listed, expected)

    def test_short_visits_persona_skips_residence_and_citizenship(self):
        importance = data.load_json(PERSONA_DIR / "retiree_short_visits.json")["importance"]
        self.assertEqual((importance["residence"], importance["citizenship"]), ("none", "none"))

    def test_personas_rank_on_real_data(self):
        ctx = self.context()
        auto = {c for c, _ in knockouts.proposed_exclusions(self.countries)}
        researched_cats = [k for k in CATEGORY_KEYS
                           if CATEGORY_FACTS[k] and set(CATEGORY_FACTS[k]) <= common.RESEARCHED_KEYS]
        for name in PERSONA_NAMES + LIFESTYLES:
            with self.subTest(name):
                answers = data.load_json(PERSONA_DIR / f"{name}.json")
                self.assertEqual(validate_answers(answers, self.countries), [])
                result = rank(answers, propose_weights(answers)[0], ctx)
                self.assertGreater(len(result.ranked), 0, name)
                self.assertFalse(auto & {r.code for r in result.ranked}, name)
                for row in result.ranked[:20]:
                    self.assertFalse([f for f in row.flags
                                      if f.startswith("missing:") and f.split(":")[1] in researched_cats],
                                     (name, row.code))

    def test_order_does_not_depend_on_the_reference(self):
        ctx = self.context()
        base = data.load_json(PERSONA_DIR / "remote_dev.json")
        base["importance"]["safety"] = "must"
        base["preferences"]["safety_limit"] = "same"
        # Reasons that never put a country out. The others do, and which ones depends on the home country.
        base["why_move"] = ["climate", "cost"]
        weights = propose_weights(base)[0]
        totals = {}
        for reference in ("EG", "CH"):
            answers = dict(base, reference_country=reference)
            self.assertEqual(validate_answers(answers, self.countries), [])
            totals[reference] = [(r.code, r.total) for r in rank(answers, weights, ctx).ranked]
        both = dict(totals["EG"]).keys() & dict(totals["CH"]).keys()
        self.assertTrue(both)
        self.assertEqual([t for t in totals["EG"] if t[0] in both],
                         [t for t in totals["CH"] if t[0] in both])
        # The comparison and the safety limit do follow the reference.
        eg, ch = (dict(base, reference_country=c) for c in ("EG", "CH"))
        self.assertNotEqual(comparison_md(["PT"], eg, ctx), comparison_md(["PT"], ch, ctx))
        over = [{code for code, c in self.countries.items() if homicide_fail(c, a, ctx)} for a in (eg, ch)]
        # Switzerland as home is stricter: it removes every country Egypt removes, and more.
        self.assertLess(*over)

    def test_a_permit_for_backed_start_ups_is_no_way_in_for_a_freelancer(self):
        """These ask for investors, an incubator or a state body behind the company, so no freelancer gets one."""
        for code in ("GB", "LT", "MY", "QA", "SA", "SG"):
            fact = self.countries[code]["facts"]["residence_routes"]
            self.assertNotIn("self_employed", [route["type"] for route in fact["value"]], code)
            self.assertIn("not stored as self_employed", fact["source"], code)

    def test_the_stay_shown_goes_with_the_money_shown(self):
        """Croatia: 43,470 EUR in savings buy 12 months, 18 months ask for 65,205 EUR."""
        person = {"nationalities": ["US"], "income_source": "remote_job", "stay": "up_to_3y",
                  "monthly_income_usd": 2000, "savings_usd": 50000}
        self.assertEqual(knockouts.ways_in("HR", self.countries["HR"], person),
                         ["remote worker (46,469 USD in savings, up to 12 months)"])
        self.assertIn("remote worker (69,704 USD in savings, up to 18 months)", [
            way for route in self.countries["HR"]["facts"]["residence_routes"]["value"] if route.get("min_funds_usd")
            for way in knockouts.ways_in("HR", {"facts": {"residence_routes": {"value": [route]}}},
                                         dict(person, savings_usd=70000))])
        self.assertEqual(knockouts.ways_in("BG", self.countries["BG"], dict(person, monthly_income_usd=2950)),
                         ["remote worker (2,940 USD a month, up to 24 months)"])

    def test_a_passport_the_page_does_not_settle_is_not_excluded(self):
        excluded = {code for route in self.countries["CV"]["facts"]["residence_routes"]["value"]
                    for code in route["excluded_nationalities"]}
        self.assertFalse(excluded & {"US", "CA", "MX", "JM", "CR", "CU", "PA", "TR"})
        self.assertLessEqual({"EG", "IN"}, excluded)

    def test_a_family_sees_first_what_it_can_pay(self):
        """A freelancer with 2,800 USD a month and three dependants saw ten countries that cost more than that."""
        ctx = self.context()
        a = self.leaving("KR", "family", "schools")
        a.update(income_source="freelance_business", monthly_income_usd=2800, savings_usd=26000, budget_usd=2400,
                 invest="no", need_local_job="no", why_move=[])
        a["importance"] = dict(dict.fromkeys(a["importance"], "nice"), residence="very", citizenship="very",
                               safety="very", services="very", taxes="none", culture="none", religion="none",
                               distance="none", ownership="none")
        result = rank(a, propose_weights(a)[0], ctx)
        self.assertGreater(result.ranked[0].cost, 2800)
        self.assertTrue(result.budget_first, result.budget_line)

    def test_a_far_away_first_country_within_the_budget_does_not_lead(self):
        ctx = self.context()
        # 600 and not the 700 of the file, where the gap sits right at the limit of 20 points.
        student = {**data.load_json(PERSONA_DIR / "student.json"), "budget_usd": 600}
        result = rank(student, propose_weights(student)[0], ctx)
        self.assertFalse(result.budget_first)
        self.assertRegex(result.budget_line, r"The first country within 600 USD is number \d+ of \d+, with [\d.]+ "
                                             r"points against [\d.]+\. The lowest living cost among the first ten is")

    def test_a_missing_living_cost_is_the_one_of_a_neighbour(self):
        ctx = self.context()
        for code, country in ctx.countries.items():
            self.assertIsNotNone(data.fact(country, "cost_single_usd"), code)
        self.assertIsNone(data.fact(self.countries["LI"], "cost_single_usd"))
        like = {code: c["cost_like"] for code, c in ctx.countries.items() if "cost_like" in c}
        self.assertEqual((like["LI"], like["MC"], like["VE"], len(like)), ("CH", "FR", "CO", 13))
        person = data.load_json(PERSONA_DIR / "family_job_seeker.json")
        self.assertEqual(living_cost("LI", ctx.countries["LI"], person, ctx), living_cost("CH", ctx.countries["CH"], person, ctx))
        result = rank(person, propose_weights(person)[0], ctx)
        row = next(r for r in result.ranked if r.code == "LI")
        self.assertIn("cost-like:CH", row.flags)
        self.assertNotIn("missing:cost", row.flags)
        self.assertRegex(_ranking_md(result, ctx, person), r"\| Liechtenstein \| [\d.]+ \| [\d,]+ \(as in Switzerland\) \|")

    def leaving(self, home, profile, reason):
        """A person of one profile who leaves `home` for one reason."""
        source, family = {"early_career": ("job_seeker", "single"), "family": ("job_seeker", "married_children"),
                          "retired": ("retired_passive", "married"), "remote_worker": ("remote_job", "single")}[profile]
        given = {"nationalities": [home], "current_country": home, "languages": ["en"], "why_move": [reason],
                 "monthly_income_usd": 4000, "savings_usd": 100000, "budget_usd": 4000,
                 "income_source": source, "family": family, "spouse_nationalities": []}
        return build_answers(profile, given, data.load_json(common.DATA_DIR / "personas.json"))[0]

    def test_the_home_rule_leaves_a_list_for_people_from_high_ranking_homes(self):
        """Before the top fifth counted, a retired couple from the US who left for healthcare got no country."""
        ctx = self.context()
        for profile in ("early_career", "family", "retired", "remote_worker"):
            for home in ("US", "CA", "KR", "CN"):
                for reason in LEAVING:
                    with self.subTest((profile, home, reason)):
                        # Weights only change the order, so none are needed to count.
                        listed = rank(self.leaving(home, profile, reason), {}, ctx).ranked
                        self.assertGreaterEqual(len(listed), FEW)

    def test_the_top_fifth_changes_nothing_for_a_home_below_it(self):
        """What is at or below such a home is below the top fifth too, so the second half of the rule never counts."""
        ctx = self.context()
        for home in ("EG", "IN", "PH", "NG", "TR"):
            for reason in LEAVING:
                with self.subTest((home, reason)):
                    answers = self.leaving(home, "family", reason)
                    base = home_numbers(answers, ctx)
                    here = compared(reason, home, reference(answers, ctx), {}, answers, ctx, base)[2]
                    self.assertLess(here, base.top_fifth[reason])

    def test_quick_fixtures_hold_what_persona_writes(self):
        """A changed profile fails here, so the fixtures never go stale unseen."""
        personas = data.load_json(common.DATA_DIR / "personas.json")
        # The student profile is not one of the four that are offered. Its people are in personas_study.
        self.assertEqual(sorted([*QUICK_PERSONAS.values(), "student"]), sorted(personas))
        for name, profile in QUICK_PERSONAS.items():
            with self.subTest(name):
                stored = data.load_json(PERSONA_DIR / f"{name}.json")
                self.assertEqual(stored["persona"], profile)
                self.assertEqual(build_answers(profile, stored, personas)[0], stored)

    def test_the_lifestyle_changes_the_list_and_explain_says_why(self):
        ctx, texts, results = self.context(), {}, {}
        for name in LIFESTYLES:
            answers = data.load_json(PERSONA_DIR / f"{name}.json")
            weights = propose_weights(answers)[0]
            results[name] = rank(answers, weights, ctx)
            texts[name] = explain_md([results[name].ranked[0].code], answers, weights, ctx)
        comfort, saver = (results[name].ranked for name in LIFESTYLES)
        self.assertEqual({r.code for r in comfort}, {r.code for r in saver})
        self.assertNotEqual([r.code for r in comfort[:10]], [r.code for r in saver[:10]])
        within = [sum(r.cost is not None and r.cost <= 1300 for r in rows) for rows in (comfort, saver)]
        self.assertLess(within[0], within[1])
        for text in texts.values():
            self.assertRegex(text, r"saver [\d,]+, your way [\d,]+, comfortable [\d,]+ \(model\)")
            self.assertRegex(text, r"\| cost \|.*a month for your household \(model, your way of living\)")

    def test_the_test_people_differ(self):
        people = [data.load_json(PERSONA_DIR / f"{name}.json") for name in PERSONA_NAMES]
        self.assertEqual(len({p["nationalities"][0] for p in people}), len(people))
        self.assertLessEqual({"muslim", "christian", "none", "prefer_not"}, {p["religion"] for p in people})
        self.assertEqual({p["family"] for p in people},
                         {"single", "married", "married_children", "single_children"})

    def test_muslim_and_christian_get_different_religion_scores_in_egypt(self):
        ctx = self.context()
        base = data.load_json(PERSONA_DIR / "student.json")
        scores = [score_category("religion", "EG", self.countries["EG"], dict(base, religion=faith), ctx)
                  for faith in ("muslim", "christian")]
        self.assertGreater(scores[0], scores[1])

    def test_old_answers_keep_their_must_removals(self):
        """Without the new preferences the three filters remove what they removed before."""

        def old_reason(key, country, answers):
            def value(name):
                return data.fact(country, name)

            if key == "rule_of_law":
                return value("cpi") is not None and value("cpi") <= 33
            if key == "safety":
                return ((value("homicide_rate") is not None and value("homicide_rate") >= 8)
                        or value("conflict_risk") == "active_war")
            chosen = answers["preferences"].get("services") or []
            return any(value(SERVICE_FACTS[s]) is not None and value(SERVICE_FACTS[s]) < 4 for s in chosen)

        keys = ("rule_of_law", "safety", "services")
        ctx = self.context()
        for name in FULL_PERSONAS:
            with self.subTest(name):
                answers = data.load_json(PERSONA_DIR / f"{name}.json")
                self.assertNotIn("justice", answers["preferences"])
                self.assertNotIn("health_costs", answers["preferences"])
                self.assertNotIn("safety_limit", answers["preferences"])
                self.assertNotIn("reference_country", answers)
                self.assertNotIn("rent_now_usd", answers)
                answers["importance"].update({k: "must" for k in keys})
                self.assertEqual(validate_answers(answers, self.countries), [])
                for key in keys:
                    removed = {code for code, c in self.countries.items()
                               if knockouts.must_fail(key, code, c, answers, ctx)}
                    before = {code for code, c in self.countries.items() if old_reason(key, c, answers)}
                    self.assertEqual(removed, before, key)
                    self.assertTrue(before or key == "services", key)
                result = rank(answers, propose_weights(answers)[0], ctx)
                for row in result.ranked:
                    self.assertEqual("unknown-must:rule_of_law" in row.flags,
                                     "cpi" not in self.countries[row.code]["facts"], row.code)


if __name__ == "__main__":
    unittest.main()
