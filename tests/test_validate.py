import unittest

from tests.scoring_helpers import answers
from wtm.constants import CATEGORY_KEYS
from wtm.validate import validate_answers, validate_weights


def full(**kw):
    return answers(importance={k: "nice" for k in CATEGORY_KEYS}, **kw)


def weights(**kw):
    w = {k: 0 for k in CATEGORY_KEYS}
    w.update(kw)
    return w


class ValidateAnswersTest(unittest.TestCase):
    def test_complete_answers_are_valid(self):
        a = full(cultures=["western"], services=["healthcare"], ownership=["property"], language={"mode": "close"},
                 kept_countries=["BB"])
        self.assertEqual(validate_answers(a), [])

    def test_lowercase_country_codes_are_problems(self):
        problems = validate_answers(full(nationalities=["br"], current_country="br"))
        self.assertTrue(any("nationalities" in p for p in problems))
        self.assertTrue(any("current_country" in p for p in problems))

    def test_unknown_income_source_is_a_problem(self):
        self.assertTrue(any("income_source" in p for p in validate_answers(full(income_source="freelance"))))

    def test_unknown_service_and_ownership_are_problems(self):
        problems = validate_answers(full(services=["internet"], ownership=["land"]))
        self.assertTrue(any("services" in p for p in problems))
        self.assertTrue(any("ownership" in p for p in problems))

    def test_bad_and_missing_importance_are_problems(self):
        imp = {k: "nice" for k in CATEGORY_KEYS}
        imp["safety"] = "high"
        del imp["jobs"]
        problems = validate_answers(answers(importance=imp))
        self.assertTrue(any("safety" in p for p in problems))
        self.assertTrue(any("jobs" in p for p in problems))

    def test_target_language_needs_a_target(self):
        self.assertTrue(validate_answers(full(language={"mode": "target"})))


class ValidateWeightsTest(unittest.TestCase):
    def test_unknown_key_is_a_problem(self):
        self.assertTrue(any("rule of law" in p for p in validate_weights({"rule of law": 100}, full())))

    def test_total_must_be_100(self):
        self.assertTrue(any("100" in p for p in validate_weights(weights(cost=90), full())))

    def test_declared_custom_key_is_allowed(self):
        a = full(custom_categories=[{"key": "pets", "label": "Pets", "importance": "very"}])
        self.assertEqual(validate_weights(weights(cost=90, **{"custom:pets": 10}), a), [])


if __name__ == "__main__":
    unittest.main()
