import unittest
from datetime import datetime

from tables import db, seating

FRIDAY = datetime(2026, 5, 1, 19, 0)


class SeatingTest(unittest.TestCase):
    def setUp(self):
        self.conn = db.connect(":memory:")
        self.addCleanup(self.conn.close)

    def test_smallest_table_that_fits(self):
        self.assertEqual(seating.book(self.conn, "Pia Lund", "555-2044", FRIDAY, 2), 1)
        self.assertEqual(seating.book(self.conn, "Otto Beck", "555-2045", FRIDAY, 2), 2)

    def test_only_one_table_for_eight(self):
        self.assertEqual(seating.book(self.conn, "Iris Gallo", "555-2046", FRIDAY, 8), 9)
        self.assertIsNone(seating.book(self.conn, "Joel Hahn", "555-2047", FRIDAY, 8))
