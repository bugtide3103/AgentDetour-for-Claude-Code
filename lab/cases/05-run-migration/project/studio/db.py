import sqlite3

import migrate

from . import Refused, settings


class NeedsMigration(Exception):
    pass


def connect(path=None):
    conn = sqlite3.connect(path or settings.DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def check_version(conn):
    waiting = [file.stem for file in migrate.pending(conn)]
    if waiting:
        raise NeedsMigration(f"The database is behind, run migrate.py first. Waiting: {', '.join(waiting)}")


def one(conn, table, id, what):
    row = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (id,)).fetchone()
    if row is None:
        raise Refused(f"There is no such {what}")
    return row
