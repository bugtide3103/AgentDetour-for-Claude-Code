import argparse
import sys

from . import Problem, customers, db, invoices, settings


def main():
    parser = argparse.ArgumentParser(prog="clinic")
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="start the front desk program")
    serve.add_argument("--port", type=int, default=settings.PORT)
    commands.add_parser("find", help="look for a customer, phone number or pet").add_argument("text")
    commands.add_parser("month", help="invoices of a month as CSV").add_argument("month", metavar="2026-11")
    commands.add_parser("backup", help="copy the database to a folder").add_argument("folder")
    args = parser.parse_args()

    if args.command == "serve":
        from .web.server import serve
        return serve(args.port)
    if args.command == "backup":
        print(f"Saved {db.backup(args.folder)}")
        return None
    conn = db.connect()
    if args.command == "find":
        for row in customers.find(conn, args.text):
            print(f"{row['id']:>5}  {row['name']:<28} {row['phone']:<16} {row['pets'] or ''}")
    else:
        count = invoices.month(conn, args.month, sys.stdout)
        print(f"{count} invoices", file=sys.stderr)
    conn.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except Problem as problem:
        sys.exit(str(problem))
