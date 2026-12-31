import unittest
from datetime import date, datetime

from box import db, members, packing

MONDAY = datetime(2026, 3, 9, 10, 0)
THURSDAY = date(2026, 3, 12)
IBAN = "NL91 ABNA 0417 1643 00"


class BoxTest(unittest.TestCase):
    def setUp(self):
        self.conn = db.connect(":memory:")
        self.addCleanup(self.conn.close)
        self.conn.executemany("INSERT INTO farms VALUES (?, ?)", [(1, "Rietveld"), (2, "Long Acre")])

    def join(self, name="Fien Duval", address="12 Weir Street", size="medium", **more):
        data = {"name": name, "email": f"{name.split()[0].lower()}@mail.example", "address": address, "size": size, "iban": IBAN, **more}
        return members.by_key(self.conn, members.join(self.conn, data, MONDAY)["key"])["id"]

    def grow(self, day=THURSDAY):
        packing.set_harvest(self.conn, day, [
            {"farm": "Rietveld", "vegetable": "Celery", "unit": "piece", "small": 1, "medium": 1, "large": 2},
            {"farm": "Long Acre", "vegetable": "carrots", "unit": "kg", "small": 0.5, "medium": 1, "large": 1.5},
            {"farm": "Long Acre", "vegetable": "leek", "unit": "piece", "small": 2, "medium": 3, "large": 4},
        ])
