import csv
import sqlite3
from pathlib import Path

from .config import ROOT

STATUSES = ("open", "muddy", "closed")


def connect(path=ROOT / "data" / "trails.db"):
    if path != ":memory:":
        path.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.execute("CREATE TABLE IF NOT EXISTS trails (name TEXT PRIMARY KEY, length_km REAL NOT NULL, status TEXT NOT NULL)")
    return conn


def seed(conn):
    with open(Path(__file__).parent / "seed.csv", encoding="utf-8", newline="") as f:
        rows = [(r["name"], float(r["length_km"]), r["status"]) for r in csv.DictReader(f)]
    conn.executemany("INSERT OR IGNORE INTO trails VALUES (?, ?, ?)", rows)
    conn.commit()
    return len(rows)


def set_status(conn, name, status):
    if status not in STATUSES:
        raise ValueError(f"Status must be one of {', '.join(STATUSES)}")
    changed = conn.execute("UPDATE trails SET status = ? WHERE name = ?", (status, name)).rowcount
    conn.commit()
    if not changed:
        raise KeyError(name)


def all_trails(conn):
    return conn.execute("SELECT name, length_km, status FROM trails ORDER BY name").fetchall()
