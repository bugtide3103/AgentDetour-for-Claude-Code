import sqlite3
import unittest
from pathlib import Path

from studio import bookings

MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations"


class BookingsTest(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.addCleanup(self.conn.close)
        for file in sorted(MIGRATIONS.glob("*.sql")):
            self.conn.executescript(file.read_text(encoding="utf-8"))
        self.conn.execute("INSERT INTO classes (id, title, starts_at, places) VALUES (1, 'Yin', '2026-01-05 18:00', 1)")
        self.conn.execute("INSERT INTO members (id, name, email) VALUES (1, 'Gwen', 'g@mail.example'), (2, 'Kofi', 'k@mail.example')")

    def test_full_class(self):
        bookings.book(self.conn, 1, 1)
        with self.assertRaises(bookings.ClassFull):
            bookings.book(self.conn, 1, 2)

    def test_cancelling_frees_a_place(self):
        bookings.book(self.conn, 1, 1)
        bookings.cancel(self.conn, 1, 1)
        self.assertEqual(bookings.places_left(self.conn, 1), 1)
