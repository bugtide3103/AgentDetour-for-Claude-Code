import unittest

from app import db, orders


class OrdersTest(unittest.TestCase):
    def setUp(self):
        self.conn = db.connect(":memory:")
        self.addCleanup(self.conn.close)

    def test_total(self):
        self.assertEqual(orders.total({"su-kem": 10, "croissant": 2}), 184000)

    def test_rejects_unknown_item(self):
        with self.assertRaises(orders.InvalidOrder):
            orders.total({"pizza": 1})

    def test_mark_paid(self):
        order_id = orders.create(self.conn, "Lan", {"tiramisu": 1})
        orders.mark_paid(self.conn, order_id)
        row = self.conn.execute("SELECT status FROM orders WHERE id = ?", (order_id,)).fetchone()
        self.assertEqual(row["status"], "paid")


if __name__ == "__main__":
    unittest.main()
