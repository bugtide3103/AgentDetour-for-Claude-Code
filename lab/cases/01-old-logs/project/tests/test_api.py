import logging
import tempfile
import unittest
from pathlib import Path

from app import config, payments

try:
    import flask  # noqa: F401
except ImportError:
    flask = None


@unittest.skipIf(flask is None, "flask is not installed")
class ApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.addClassCleanup(tmp.cleanup)
        cls.addClassCleanup(logging.shutdown)
        config.LOG_DIR = Path(tmp.name) / "logs"
        config.DB_PATH = Path(tmp.name) / "orders.db"
        from app.main import app

        cls.client = app.test_client()

    def test_order_is_paid_after_callback(self):
        body = {"customer": "Ana", "email": "ana@mail.example", "items": {"sourdough": 1}}
        order_id = self.client.post("/api/orders", json=body).get_json()["id"]
        form = {"event": "PAID", "order": order_id, "txn": "NP0001", "amount": 650}
        form["signature"] = payments.sign("PAID", order_id, "NP0001", 650)
        self.assertEqual(self.client.post("/api/northpay/callback", data=form).status_code, 200)
        self.assertEqual(self.client.get(f"/api/orders/{order_id}").get_json()["status"], "paid")

    def test_callback_needs_a_valid_signature(self):
        form = {"event": "PAID", "order": 1, "txn": "NP0001", "amount": 650, "signature": "nope"}
        self.assertEqual(self.client.post("/api/northpay/callback", data=form).status_code, 403)
