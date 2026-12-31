import argparse
import csv
import sys
from contextlib import closing
from datetime import date, datetime, timedelta

from . import Refused, config, db, mail, packing, payments, routes, weeks


def main():
    parser = argparse.ArgumentParser(prog="box")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve", help="start the website")
    commands.add_parser("remind", help="email everybody what is in the next box")
    for name, text in (("close", "fix the boxes of this week"), ("farms", "the order for the farms"), ("packing", "the packing list"), ("sheets", "the delivery sheets")):
        commands.add_parser(name, help=text).add_argument("--day", type=date.fromisoformat, help="another Thursday")
    collect = commands.add_parser("collect", help="the file for the bank")
    collect.add_argument("month", nargs="?", metavar="2026-11")
    collect.add_argument("--last-month", action="store_true")
    commands.add_parser("city", help="what the city pays for a year").add_argument("year", type=int)
    args = parser.parse_args()

    settings, now = config.load(), datetime.now()
    if args.command == "serve":
        from .server import serve
        return serve(settings)
    day = getattr(args, "day", None) or weeks.this_delivery(now)
    with closing(db.connect(settings.data / "box.db")) as conn, conn:
        match args.command:
            case "remind":
                day = weeks.next_delivery(now)
                vegetables = [row["vegetable"] for row in packing.harvest(conn, day)]
                if not vegetables:
                    raise Refused(f"Nobody filled in what is in the box of {day}")
                mail.send(settings, [mail.reminder(settings, box, day, vegetables) for box in weeks.boxes(conn, day)])
            case "close":
                print(f"{weeks.close(conn, day)} boxes for {day}")
            case "farms":
                writer = csv.writer(sys.stdout, lineterminator="\n")
                writer.writerows([("farm", "vegetable", "unit", "amount"), *packing.farm_orders(conn, day)])
            case "packing":
                print(packing.packing_list(conn, day))
            case "sheets":
                print(routes.sheets(conn, day))
            case "collect":
                month = f"{now.replace(day=1) - timedelta(days=1):%Y-%m}" if args.last_month else args.month
                if not month:
                    raise Refused("Which month?")
                file = settings.data / f"collect-{month}.csv"
                file.write_text(payments.collect(conn, month), encoding="utf-8")
                print(f"Upload {file} to the bank")
            case "city":
                boxes, euros = payments.city_total(conn, args.year)
                print(f"{args.year}: {boxes} boxes, {euros:.2f} euros")


if __name__ == "__main__":
    try:
        main()
    except Refused as refused:
        sys.exit(str(refused))
