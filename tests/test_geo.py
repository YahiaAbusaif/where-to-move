import unittest

from tests import helpers  # noqa: F401
from wtm import geo


class GeoTest(unittest.TestCase):
    def test_cairo_to_lisbon(self):
        h = geo.flight_hours((30.04, 31.24), (38.72, -9.14))
        self.assertTrue(5.0 < h < 5.5, h)

    def test_same_point(self):
        self.assertAlmostEqual(geo.flight_hours((1.0, 1.0), (1.0, 1.0)), 0.5)


if __name__ == "__main__":
    unittest.main()
