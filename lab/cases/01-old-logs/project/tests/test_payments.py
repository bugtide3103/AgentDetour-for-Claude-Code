import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from app import config, payments


class PaymentsTest(unittest.TestCase):
    def test_record_goes_to_the_monthly_file(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(config, "LOG_DIR", Path(tmp)):
            payments.record("PAID", 12, "NP0001", 650, "card", now=datetime(2026, 11, 3, 9, 30))
            line = (Path(tmp) / "payments-2026-11.log").read_text(encoding="utf-8")
        self.assertEqual(payments.parse(line)["txn"], "NP0001")

    def test_signature(self):
        good = payments.sign("PAID", 12, "NP0001", 650)
        self.assertTrue(payments.verify("PAID", 12, "NP0001", 650, good))
        self.assertFalse(payments.verify("PAID", 12, "NP0001", 1, good))
