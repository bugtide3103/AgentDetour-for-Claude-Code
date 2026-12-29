import logging
import sqlite3
from contextlib import contextmanager

from . import config

log = logging.getLogger("crumb.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY,
    customer TEXT NOT NULL,
    email TEXT NOT NULL,
    items TEXT NOT NULL,
    total INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL
)
"""


@contextmanager
def connect(path=None):
    conn = sqlite3.connect(path or config.DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.set_trace_callback(log.debug)
    try:
        conn.execute(SCHEMA)
        yield conn
        conn.commit()
    finally:
        conn.close()
