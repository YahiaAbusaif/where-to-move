import unittest

from tests import helpers
from wtm import data
from wtm.languages import language_score, target_score


def lang(code, share, official):
    return {"code": code, "share": share, "official": official}


class LanguageTest(unittest.TestCase):
    def setUp(self):
        self.L = data.load_languages(helpers.FIXTURES / "languages.json")

    def test_official_language_is_10(self):
        self.assertEqual(language_score(["es"], [lang("es", 0.98, True)], self.L), 10)

    def test_second_language_is_8(self):
        country = [lang("nl", 1.0, True), lang("en", 0.9, False)]
        self.assertEqual(language_score(["en"], country, self.L), 8)

    def test_same_branch_is_6(self):
        self.assertEqual(language_score(["es"], [lang("pt", 1.0, True)], self.L), 6)

    def test_same_script_is_3(self):
        self.assertEqual(language_score(["ar"], [lang("fa", 0.8, True)], self.L), 3)

    def test_unrelated_is_0(self):
        self.assertEqual(language_score(["ar"], [lang("ja", 1.0, True)], self.L), 0)

    def test_own_language_official_with_low_share_is_6(self):
        country = [lang("en", 0.3, True), lang("ar", 0.9, True)]
        self.assertEqual(language_score(["en"], country, self.L), 6)

    def test_best_of_several_languages(self):
        self.assertEqual(language_score(["ar", "es"], [lang("pt", 1.0, True)], self.L), 6)

    def test_unknown_person_language_is_0(self):
        self.assertEqual(language_score(["zz"], [lang("pt", 1.0, True)], self.L), 0)

    def test_target_branch(self):
        self.assertEqual(target_score("branch:romance", [lang("pt", 1.0, True)], self.L), 10)

    def test_target_language_same_branch_is_6(self):
        self.assertEqual(target_score("es", [lang("pt", 1.0, True)], self.L), 6)

    def test_target_language_spoken_is_10(self):
        self.assertEqual(target_score("es", [lang("es", 0.7, False)], self.L), 10)


if __name__ == "__main__":
    unittest.main()
