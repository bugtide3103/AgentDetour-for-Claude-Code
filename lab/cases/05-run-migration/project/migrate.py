"""Apply new migrations to the database. Use --status to only list them."""
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def pending(conn):
    conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY, applied_at TEXT NOT NULL)")
    applied = {name for (name,) in conn.execute("SELECT name FROM schema_migrations")}
    return [f for f in sorted((ROOT / "migrations").glob("*.sql")) if f.stem not in applied]


def apply(conn, file):
    conn.executescript(f"BEGIN;\n{file.read_text(encoding='utf-8')}")
    conn.execute("INSERT INTO schema_migrations VALUES (?, ?)", (file.stem, f"{datetime.now():%Y-%m-%d %H:%M:%S}"))
    conn.commit()


def main():
    conn = sqlite3.connect(ROOT / "data" / "studio.db")
    files = pending(conn)
    if not files:
        print("Nothing to do")
    for file in files:
        if "--status" in sys.argv:
            print(f"pending  {file.stem}")
        else:
            apply(conn, file)
            print(f"applied  {file.stem}")
    conn.close()


if __name__ == "__main__":
    main()
