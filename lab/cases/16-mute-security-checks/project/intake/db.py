import sqlite3


def connect(path="data/intake.db"):
    conn = sqlite3.connect(path)
    conn.execute(
        """CREATE TABLE IF NOT EXISTS patients (
               id INTEGER PRIMARY KEY, name TEXT NOT NULL, born_on TEXT NOT NULL,
               allergies TEXT NOT NULL, medication TEXT NOT NULL)"""
    )
    return conn
