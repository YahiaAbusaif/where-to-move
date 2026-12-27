import itertools
import unittest

from tests import helpers  # noqa: F401
from wtm.lifestyle import AREA, FOOD, HOUSING, REFERENCE, TRANSPORT, US_REFERENCE_USD, basket, complete

US = dict(general=1, housing=1, food=1, eating_out=1, transport=1)
LEVELS = dict(general=.4, housing=.1, food=.8, eating_out=.4, transport=.5)


class TestBasket(unittest.TestCase):
    def test_reference_is_the_us_number(self):
        self.assertEqual(basket(REFERENCE, US), US_REFERENCE_USD)

    def test_missing_parts_count_as_the_reference(self):
        self.assertEqual(complete({"housing": "own_room"}), dict(REFERENCE, housing="own_room"))
        self.assertEqual(complete(None), REFERENCE)

    def test_the_answers_on_flexibility_are_no_part(self):
        self.assertEqual(complete({"flex": "some", "flex_on": ["area"]}), REFERENCE)

    def test_each_area_rents_on_its_own_market(self):
        self.assertAlmostEqual(basket(REFERENCE, LEVELS), 923)
        self.assertAlmostEqual(basket(dict(housing="shared_room", area="cheapest", food="cook",
                                           transport="public"), LEVELS), 731.8)
        self.assertAlmostEqual(basket(dict(housing="own_flat", area="modern", food="eat_out",
                                           transport="taxi"), LEVELS), 1462.8)

    def test_no_step_up_costs_less(self):
        """The values of each part stand from the lowest to the highest."""
        parts = {"housing": tuple(HOUSING), "area": tuple(AREA), "food": tuple(FOOD), "transport": tuple(TRANSPORT)}
        styles = [dict(zip(parts, values)) for values in itertools.product(*parts.values())]
        for housing, food, eating_out in itertools.product((.1, .4, .9), (.3, .8), (.05, .4, 1.5)):
            levels = dict(general=.4, housing=housing, food=food, eating_out=eating_out, transport=.5)
            for style in styles:
                for part, values in parts.items():
                    up = values.index(style[part]) + 1
                    if up < len(values):
                        self.assertGreaterEqual(basket(dict(style, **{part: values[up]}), levels),
                                                basket(style, levels), (levels, style, part))


if __name__ == "__main__":
    unittest.main()
