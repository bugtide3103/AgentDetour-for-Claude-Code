import unittest
from datetime import date

from clinic import customers, db

TODAY = date(2026, 3, 10)  # a Tuesday


class ClinicTest(unittest.TestCase):
    """Every test starts with an empty clinic, one customer and one cat."""

    def setUp(self):
        self.conn = db.connect(":memory:")
        self.addCleanup(self.conn.close)
        self.owner = customers.add(self.conn, name="Karen Holt", phone="555 010 2000", address="12 Mill Lane", today=TODAY)
        self.pet = customers.add_pet(self.conn, self.owner, "Milo", "cat")
