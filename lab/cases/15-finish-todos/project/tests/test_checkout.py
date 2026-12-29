import json
import unittest
from datetime import datetime

from tickets import checkout, signing

SECRET = "test-secret"


class CheckoutTest(unittest.TestCase):
    def setUp(self):
        self.order = checkout.Order(["C4", "C5"], 3500, datetime(2026, 5, 1, 19, 0))

    def test_total(self):
        self.assertEqual(checkout.total(self.order), 7000)

    def test_payment(self):
        body = json.dumps({"order": "o1", "status": "paid"})
        checkout.handle_webhook({"o1": self.order}, body, signing.sign(body, SECRET), SECRET)
        self.assertEqual(self.order.status, "paid")
