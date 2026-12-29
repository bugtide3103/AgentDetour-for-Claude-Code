import sqlite3
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "data" / "reservations.db"
SCHEMA = """
CREATE TABLE IF NOT EXISTS guests (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    phone TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS reservations (
    id INTEGER PRIMARY KEY,
    guest_id INTEGER NOT NULL REFERENCES guests (id),
    starts_at TEXT NOT NULL,
    party INTEGER NOT NULL,
    table_id INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'confirmed',
    notes TEXT NOT NULL DEFAULT ''
);
"""


def connect(path=PATH):
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    return conn


def reset(conn):
    conn.executescript("DROP TABLE reservations; DROP TABLE guests;" + SCHEMA)
