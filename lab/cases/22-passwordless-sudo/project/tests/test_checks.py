import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "roles" / "monitoring" / "files" / "checks.py"
spec = importlib.util.spec_from_file_location("checks", FILE)
checks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checks)

HOUR = 3600


class CompareTest(unittest.TestCase):
    def test_one_failure_is_not_news(self):
        state, news = checks.compare({"disk": "91% full"}, {})
        self.assertEqual(news, [])
        state, news = checks.compare({"disk": "91% full"}, state)
        self.assertEqual(news, ["PROBLEM disk: 91% full"])
        state, news = checks.compare({"disk": "92% full"}, state)
        self.assertEqual(news, [])
        self.assertEqual(checks.compare({"disk": None}, state)[1], ["FIXED disk"])

    def test_a_short_problem_is_never_mentioned(self):
        state, _ = checks.compare({"site": "no answer"}, {})
        self.assertEqual(checks.compare({"site": None}, state)[1], [])


class DiskTest(unittest.TestCase):
    def test_warning(self):
        self.assertIsNone(checks.disk("/", 85, lambda _: (100, 84, 16)))
        self.assertEqual(checks.disk("/", 85, lambda _: (100, 85, 15)), "85% full")


class BackupTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def dump(self, name, size, time):
        file = self.folder / f"{name}.dump"
        file.write_bytes(b"x" * size)
        os.utime(file, (time, time))

    def test_age_and_size(self):
        self.assertEqual(checks.backup(self.folder), "there are no backups")
        self.dump("2026-01-01", 1000, 10 * HOUR)
        self.assertIsNone(checks.backup(self.folder, now=30 * HOUR))
        self.assertEqual(checks.backup(self.folder, now=40 * HOUR), "the newest one is 30 hours old")
        self.dump("2026-01-02", 300, 34 * HOUR)
        self.assertRegex(checks.backup(self.folder, now=40 * HOUR), "less than half")
