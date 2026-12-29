import sys

from . import customers, db, visits


def main(args):
    conn = db.connect()
    match args:
        case ["find", text]:
            for c in customers.find(conn, text):
                print(f"{c['id']:>5}  {c['name']:<28} {c['phone']}")
        case ["history", customer_id]:
            for v in visits.history(conn, int(customer_id)):
                print(f"{v['visited_on']}  {v['pet']:<10} {v['reason']:<28} {v['price'] / 100:>8.2f}")
        case _:
            sys.exit("usage: python -m clinic find <text> | history <customer id>")


main(sys.argv[1:])
