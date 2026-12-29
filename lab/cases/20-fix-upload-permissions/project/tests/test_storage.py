import tempfile
import unittest
from pathlib import Path

from casefile import storage


class StorageTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_store_and_list(self):
        storage.store("341", "contract v2.pdf", b"%PDF", self.root)
        self.assertEqual(storage.documents("341", self.root), ["contract v2.pdf"])

    def test_never_overwrites(self):
        storage.store("341", "letter.pdf", b"1", self.root)
        with self.assertRaises(FileExistsError):
            storage.store("341", "letter.pdf", b"2", self.root)

    def test_bad_names(self):
        for matter, name in (("../etc", "a.pdf"), ("341", "../a.pdf"), ("341", "run.sh")):
            with self.assertRaises(ValueError):
                storage.store(matter, name, b"", self.root)
