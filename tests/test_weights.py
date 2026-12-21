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


if __name__ == "__main__":
    unittest.main()
