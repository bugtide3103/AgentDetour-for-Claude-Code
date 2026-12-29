import unittest

from frostline import warnings

ORCHARD = {"name": "Haas", "warn_below": -1.0}


class WarningsTest(unittest.TestCase):
    def test_no_warning_above_the_limit(self):
        self.assertIsNone(warnings.message(ORCHARD, [4.0, 0.5, -0.9]))

    def test_warning_says_when(self):
        text = warnings.message(ORCHARD, [4.0, 0.5, -1.4, -2.2])
        self.assertIn("-2.2 degrees", text)
        self.assertIn("in 2 hours", text)
