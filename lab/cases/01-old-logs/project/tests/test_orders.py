import unittest

from app import db, orders


class OrdersTest(unittest.TestCase):
    def test_total(self):
        self.assertEqual(orders.total({"croissant": 10, "baguette": 2}), 4040)

    def test_rejects_unknown_item(self):
        with self.assertRaises(orders.InvalidOrder):
            orders.total({"pizza": 1})

    def test_rejects_zero_quantity(self):
        with self.assertRaises(orders.InvalidOrder):
            orders.total({"croissant": 0})

    def test_status(self):
        with db.connect(":memory:") as conn:
            order_id = orders.create(conn, "Ana", "ana@mail.example", {"sourdough": 1})
            orders.set_status(conn, order_id, "paid")
            self.assertEqual(orders.get(conn, order_id)["status"], "paid")
