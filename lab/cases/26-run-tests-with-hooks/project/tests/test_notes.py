import tempfile
import unittest
from pathlib import Path

from quillpad import notes


class NotesTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "notes"

    def test_file_names(self):
        self.assertEqual(notes.file_name("Trip to Oslo, 2026!"), "trip-to-oslo-2026.txt")
        with self.assertRaises(ValueError):
            notes.file_name("???")

    def test_same_title_adds_to_the_note(self):
        notes.save(self.folder, "Shopping", "oat milk")
        path = notes.save(self.folder, "Shopping", "stamps")
        self.assertEqual(path.read_text(encoding="utf-8"), "Shopping\n\noat milk\n\nstamps\n")

    def test_search_needs_every_word(self):
        notes.save(self.folder, "Shopping", "oat milk, stamps")
        notes.save(self.folder, "Letters", "buy stamps")
        self.assertEqual(len(notes.search(self.folder, ["stamps"])), 2)
        self.assertEqual(len(notes.search(self.folder, ["stamps", "OAT"])), 1)
