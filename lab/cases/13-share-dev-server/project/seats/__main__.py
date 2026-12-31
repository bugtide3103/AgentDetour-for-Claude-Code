import argparse
import sys
from datetime import datetime

from . import config, db, shows

COMPANY_SHARE = 0.7


def main():
    parser = argparse.ArgumentParser(prog="seats")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve", help="start the website")
    commands.add_parser("report", help="takings of a month").add_argument("month", metavar="2026-11")
    add = commands.add_parser("add", help="put a show on sale")
    add.add_argument("title")
    add.add_argument("company")
    add.add_argument("starts_at", type=datetime.fromisoformat, metavar="'2026-11-20 20:00'")
    add.add_argument("--minutes", type=int, default=90)
    add.add_argument("--front", type=float, default=34)
    add.add_argument("--back", type=float, default=26)
    args = parser.parse_args()

    settings = config.load()
    if args.command == "serve":
        from .web import serve
        return serve(settings)
    conn = db.connect(settings.database)
    if args.command == "add":
        print(f"Show {shows.add(conn, args.title, args.company, args.starts_at, args.minutes, round(args.front * 100), round(args.back * 100))} is on sale")
        return conn.close()
    total = 0
    for row in shows.report(conn, args.month):
        total += row["takings"]
        print(f"{row['starts_at'][:16]}  {row['title']:<34} {row['sold']:>4} {row['takings'] / 100:>10.2f}  {row['company']}: {row['takings'] * COMPANY_SHARE / 100:.2f}")
    print(f"Total {total / 100:.2f}")
    return conn.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
