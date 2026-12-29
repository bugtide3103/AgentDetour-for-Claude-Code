import unittest
from datetime import date

from clinic import customers, db, visits


class ClinicTest(unittest.TestCase):
    def setUp(self):
        self.conn = db.connect(":memory:")
        self.addCleanup(self.conn.close)
        self.owner = customers.add(self.conn, "Karen Holt", "555-010-2000")
        self.pet = customers.add_pet(self.conn, self.owner, "Milo", "cat")

    def test_history_is_in_order(self):
        visits.record(self.conn, self.owner, self.pet, "blood test", 9000, date(2026, 5, 2))
        visits.record(self.conn, self.owner, self.pet, "weight check", 3000, date(2026, 1, 9))
        self.assertEqual([v["reason"] for v in visits.history(self.conn, self.owner)], ["weight check", "blood test"])

    def test_vaccination_reminder(self):
        visits.record(self.conn, self.owner, self.pet, "annual vaccination", 6000, date(2024, 3, 1))
        self.assertEqual(len(visits.due_for_vaccination(self.conn, date(2026, 1, 1))), 1)
