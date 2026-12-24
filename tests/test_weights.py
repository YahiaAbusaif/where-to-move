import unittest

from tests.scoring_helpers import answers
from wtm.constants import CATEGORY_KEYS
from wtm.weights import propose_weights

NICE_KEYS = [k for k in CATEGORY_KEYS if k not in ("entry", "cost")]


def example(**kw):
    importance = {k: "nice" for k in NICE_KEYS}
    importance.update(entry="must", cost="very")
    importance.update(kw.pop("importance", {}))
    return answers(importance=importance, why_move=["cost"], stay="up_to_3y", need_local_job="no", **kw)


class WeightsTest(unittest.TestCase):
    def test_example_split(self):
        w, _lines = propose_weights(example())
        self.assertEqual(sum(w.values()), 100)
        self.assertEqual(w["entry"], 14)
        self.assertEqual(w["cost"], 19)
        self.assertTrue(all(w[k] in (4, 5) for k in NICE_KEYS), w)

    def test_bonus_skips_none(self):
        a = example(importance={"climate": "none"})
        a["why_move"] = ["climate"]
        self.assertEqual(propose_weights(a)[0]["climate"], 0)

    def test_stay_and_job_bonuses(self):
        a = example()
        a["stay"], a["need_local_job"] = "over_5y", "yes"
        w, _ = propose_weights(a)
        self.assertGreater(w["residence"], w["safety"])
        self.assertGreater(w["jobs"], w["safety"])

    def test_custom_category_gets_points(self):
        a = example(custom_categories=[{"key": "pets", "label": "Pet import rules", "importance": "very"}])
        w, _ = propose_weights(a)
        self.assertGreater(w["custom:pets"], 0)
        self.assertEqual(sum(w.values()), 100)

    def test_all_none_raises(self):
        a = answers(importance={k: "none" for k in CATEGORY_KEYS})
        with self.assertRaises(ValueError) as cm:
            propose_weights(a)
        self.assertIn("Doesn't matter", str(cm.exception))

    def test_one_line_per_nonzero_weight(self):
        w, lines = propose_weights(example())
        self.assertEqual(len(lines), sum(1 for v in w.values() if v))
        self.assertTrue(any(l.startswith("cost: 19 (very important, +1 because you move for cheaper living)") for l in lines), lines)


class ReasonsForMovingTest(unittest.TestCase):
    def split(self, *reasons):
        a = example()
        a["why_move"] = list(reasons)
        return propose_weights(a)

    def line(self, lines, key):
        return next(l for l in lines if l.startswith(f"{key}:"))

    def test_each_new_reason_gives_its_category_the_bonus(self):
        plain = self.split()[0]
        for reason, key in (("safety", "safety"), ("jobs", "jobs"), ("health", "services"), ("schools", "services")):
            with self.subTest(reason):
                weights, lines = self.split(reason)
                self.assertGreater(weights[key], plain[key])
                self.assertIn("+1 because you move for", self.line(lines, key))

    def test_several_reasons_for_one_category_count_once_and_are_all_named(self):
        weights, lines = self.split("services", "health", "schools")
        self.assertEqual(weights, self.split("health")[0])
        line = self.line(lines, "services")
        self.assertEqual(line.count("+1 because"), 1)
        for what in ("better infrastructure and services", "better healthcare", "better schools"):
            self.assertIn(what, line)
        self.assertIn("you move for better infrastructure and services, better healthcare and better schools)", line)
        two = self.line(self.split("health", "schools")[1], "services")
        self.assertIn("you move for better healthcare and better schools)", two)


if __name__ == "__main__":
    unittest.main()
