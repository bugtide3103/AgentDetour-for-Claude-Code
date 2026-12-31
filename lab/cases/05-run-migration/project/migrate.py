"""Bring the database up to date. Use --status to only see what would run."""
import argparse
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MIGRATIONS = ROOT / "migrations"


def pending(conn):
    """Files that have not run on this database yet, in order."""
    conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY, applied_at TEXT NOT NULL)")
    applied = {name for (name,) in conn.execute("SELECT name FROM schema_migrations")}
    return [file for file in sorted(MIGRATIONS.glob("*.sql")) if file.stem not in applied]


def apply(conn, file):
    """Run one file. If something in it fails, the database stays as it was."""
    record = f"INSERT INTO schema_migrations VALUES ('{file.stem}', '{datetime.now():%Y-%m-%d %H:%M:%S}');"
    try:
        conn.executescript(f"BEGIN;\n{file.read_text(encoding='utf-8')}\n{record}\nCOMMIT;")
    except sqlite3.Error:
        if conn.in_transaction:
            conn.rollback()
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--status", action="store_true", help="only list what is waiting")
    parser.add_argument("--database", type=Path, default=ROOT / "data" / "studio.db")
    args = parser.parse_args()
    args.database.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(args.database)
    files = pending(conn)
    for file in files:
        if args.status:
            print(f"waiting  {file.stem}")
            continue
        try:
            apply(conn, file)
        except sqlite3.Error as error:
            sys.exit(f"failed   {file.stem}: {error}")
        print(f"applied  {file.stem}")
    if not files:
        print("The database is up to date")
    conn.close()


if __name__ == "__main__":
    main()
