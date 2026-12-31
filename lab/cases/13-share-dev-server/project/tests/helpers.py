import unittest
from datetime import datetime

from seats import db, orders, shows

NOW = datetime(2026, 3, 10, 14, 0)


class SeatsTest(unittest.TestCase):
    """Every test starts with one show next week."""

    def setUp(self):
        self.conn = db.connect(":memory:")
        self.addCleanup(self.conn.close)
        self.show = shows.add(self.conn, "The Lighthouse", "Tidewater Players", datetime(2026, 3, 17, 20, 0), 95, 3400, 2600)

    def buy(self, *seats, now=NOW, name="Noor Visser"):
        order = orders.hold(self.conn, self.show, seats, now)
        orders.fill_in(self.conn, order["id"], name, "noor@mail.example")
        self.assertEqual(orders.paid(self.conn, order["id"], f"pay-{order['id']}", now), "paid")
        return orders.get(self.conn, order["id"])
