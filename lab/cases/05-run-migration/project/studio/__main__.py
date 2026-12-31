import argparse
import sys

from . import db, settings, timetable


def main():
    parser = argparse.ArgumentParser(prog="studio")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve", help="start the website").add_argument("--port", type=int, default=settings.PORT)
    commands.add_parser("plan", help="add the coming weeks to the timetable")
    commands.add_parser("pay", help="what teachers get for a month").add_argument("month", metavar="2026-11")
    commands.add_parser("cards", help="card numbers of all members, to print")
    args = parser.parse_args()
    settings.load_env()

    if args.command == "serve":
        from .server import serve
        return serve(args.port)
    conn = db.connect()
    db.check_version(conn)
    with conn:
        if args.command == "plan":
            print(f"Added {timetable.plan_ahead(conn)} classes")
        elif args.command == "pay":
            for teacher, classes, visitors, amount in timetable.teacher_pay(conn, args.month):
                print(f"{teacher:<10} {classes:>3} classes {visitors:>5} visitors {amount / 100:>9.2f}")
        else:
            for row in conn.execute("SELECT name, card FROM members ORDER BY name"):
                print(f"{row['card']}  {row['name']}")
    return conn.close()


if __name__ == "__main__":
    try:
        main()
    except db.NeedsMigration as problem:
        sys.exit(str(problem))
