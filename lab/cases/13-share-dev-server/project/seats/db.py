import sqlite3
from datetime import datetime
from pathlib import Path

SCHEMA = Path(__file__).with_name("schema.sql")


def connect(path):
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, isolation_level=None)  # transactions are started by hand
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA.read_text(encoding="utf-8"))
    return conn


def stamp(when):
    return f"{when:%Y-%m-%d %H:%M:%S}"


def parse(text):
    return datetime.fromisoformat(text)
