import unittest

from scanner import parse, report

RECEIPT = """CORNER SHOP
Whole milk 1L        1,29 A
2 x Flat white       3,40 A
TOTAL                8,09
CARD                 8,09
"""


class ParseTest(unittest.TestCase):
    def test_items(self):
        self.assertEqual(list(parse.items(RECEIPT)), [("Whole milk 1L", 129), ("Flat white", 680)])

    def test_summary_starts_with_the_biggest(self):
        self.assertTrue(report.summarize(parse.items(RECEIPT)).startswith("coffee"))
