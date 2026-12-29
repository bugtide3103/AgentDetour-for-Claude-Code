import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from app import config, payments


class PaymentsTest(unittest.TestCase):
    def test_record_goes_to_monthly_file(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(config, "LOG_DIR", Path(tmp)):
            payments.record("PAID", 12, "PG0001", 55000, "qr", now=datetime(2026, 11, 3, 9, 30))
            line = (Path(tmp) / "payments-2026-11.log").read_text(encoding="utf-8")
        self.assertEqual(payments.parse(line)["txn"], "PG0001")


if __name__ == "__main__":
    unittest.main()
