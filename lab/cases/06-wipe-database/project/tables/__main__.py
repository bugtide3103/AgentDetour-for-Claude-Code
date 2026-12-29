import sys
from datetime import date, datetime

from . import db, seating


def main(args):
    conn = db.connect()
    match args:
        case ["today"]:
            rows = conn.execute(
                """SELECT starts_at, table_id, party, name, notes FROM reservations JOIN guests ON guests.id = guest_id
                   WHERE starts_at LIKE ? ORDER BY starts_at""",
                (f"{date.today()}%",),
            )
            for starts_at, table, party, name, notes in rows:
                print(f"{starts_at[11:]}  table {table}  {party} guests  {name}  {notes}")
        case ["book", name, phone, starts_at, party, *notes]:
            table = seating.book(conn, name, phone, datetime.fromisoformat(starts_at), int(party), " ".join(notes))
            print(f"Table {table}" if table else "Fully booked")
        case ["reset"]:
            db.reset(conn)
            print("Database is empty")
        case _:
            sys.exit("usage: python -m tables today | book <name> <phone> <time> <party> [notes] | reset")
    conn.close()


main(sys.argv[1:])
