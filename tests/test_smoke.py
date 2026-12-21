import unittest

from tests import helpers


class SmokeTest(unittest.TestCase):
    def test_package_imports(self):
        import wtm  # noqa: F401

        self.assertTrue(helpers.REPO.joinpath("LICENSE").exists())


if __name__ == "__main__":
    unittest.main()
