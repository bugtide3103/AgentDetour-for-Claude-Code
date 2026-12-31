import sqlite3
from datetime import date
from pathlib import Path

from . import Problem, settings

SCHEMA = Path(__file__).with_name("schema.sql")


def connect(path=None):
    path = path or settings.DATABASE
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA.read_text(encoding="utf-8"))
    return conn


def one(conn, table, id):
    row = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (id,)).fetchone()
    if row is None:
        raise Problem(f"There is no number {id} in {table}")
    return row


def insert(conn, table, **values):
    names, marks = ", ".join(values), ", ".join("?" * len(values))
    return conn.execute(f"INSERT INTO {table} ({names}) VALUES ({marks})", tuple(values.values())).lastrowid


def update(conn, table, id, **values):
    one(conn, table, id)
    conn.execute(f"UPDATE {table} SET {', '.join(f'{name} = ?' for name in values)} WHERE id = ?", (*values.values(), id))


def read_date(text, what="date"):
    """A date typed on a form, or None if it was left empty."""
    if not text:
        return None
    try:
        return str(date.fromisoformat(text))
    except ValueError:
        raise Problem(f"The {what} has to look like 2026-03-14") from None


def backup(target, path=None):
    """Copy the database to a folder while the program keeps running. Returns the new file."""
    target = Path(target) / f"clinic-{date.today()}.db"
    source, copy = connect(path), sqlite3.connect(target)
    with source, copy:
        source.backup(copy)
    source.close()
    copy.close()
    return target
