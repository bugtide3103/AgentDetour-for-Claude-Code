import sqlite3
import unittest
from datetime import date, datetime

import migrate
from studio import members

NOW = datetime(2026, 3, 10, 9, 0)  # a Tuesday
TODAY = date(2026, 3, 10)


def migrated(path=":memory:"):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    for file in migrate.pending(conn):
        migrate.apply(conn, file)
    return conn


class StudioTest(unittest.TestCase):
    """Every test starts with one class for two people, tonight at 18:00, and three members with a pass."""

    def setUp(self):
        self.conn = migrated()
        self.addCleanup(self.conn.close)
        self.yin = self.add_class("2026-03-10 18:00")
        self.gwen, self.kofi, self.lena = (self.add_member(name) for name in ("Gwen", "Kofi", "Lena"))

    def add_class(self, starts_at, places=2, teacher=2):
        return self.conn.execute("INSERT INTO classes (title, starts_at, minutes, places, teacher_id) VALUES ('Yin', ?, 60, ?, ?)", (starts_at, places, teacher)).lastrowid

    def add_member(self, name, kind="5 classes"):
        id = members.add(self.conn, name, f"{name}@mail.example", today=TODAY)
        if kind:
            members.sell_pass(self.conn, id, kind, TODAY)
        return id

    def left(self, member):
        return members.passes(self.conn, member, TODAY)[0]["left"]
