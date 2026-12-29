import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT = ROOT.parent / "data" / "clinic.db"


def connect(path=DEFAULT):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
    return conn
