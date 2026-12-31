import csv
from datetime import date, timedelta

from . import Problem, db, settings

WITH_TOTAL = """SELECT invoices.*, customers.name AS customer, SUM(price) AS total
                FROM invoices JOIN customers ON customers.id = bill_to JOIN invoice_lines ON invoice_id = invoices.id"""


def euros(cents):
    return f"€{cents / 100:,.2f}"


def line(code, detail=""):
    if code not in settings.SERVICES:
        raise Problem(f"Unknown service: {code}")
    text, price = settings.SERVICES[code]
    return f"{text}: {detail}" if detail else text, price


def create(conn, customer_id, lines, visit_id=None, today=None):
    today = today or date.today()
    last = conn.execute("SELECT MAX(number) FROM invoices WHERE number LIKE ?", (f"{today.year}-%",)).fetchone()[0]
    number = f"{today.year}-{int(last[5:]) + 1 if last else 1:04d}"
    id = db.insert(conn, "invoices", number=number, bill_to=customer_id, visit_id=visit_id, issued_on=str(today))
    for text, price in lines:
        db.insert(conn, "invoice_lines", invoice_id=id, text=text, price=price)
    return id


def get(conn, id):
    row = conn.execute(f"{WITH_TOTAL} WHERE invoices.id = ? GROUP BY invoices.id", (id,)).fetchone()
    if row is None:
        raise Problem(f"There is no invoice {id}")
    return row


def lines_of(conn, id):
    return conn.execute("SELECT * FROM invoice_lines WHERE invoice_id = ? ORDER BY id", (id,)).fetchall()


def of_customer(conn, customer_id):
    return conn.execute(f"{WITH_TOTAL} WHERE bill_to = ? GROUP BY invoices.id ORDER BY number DESC", (customer_id,)).fetchall()


def unpaid(conn):
    return conn.execute(f"{WITH_TOTAL} WHERE paid_on IS NULL GROUP BY invoices.id ORDER BY issued_on").fetchall()


def is_late(invoice, today=None):
    due = date.fromisoformat(invoice["issued_on"]) + timedelta(days=settings.DAYS_TO_PAY)
    return invoice["paid_on"] is None and due < (today or date.today())


def pay(conn, id, how, today=None):
    if get(conn, id)["paid_on"]:
        raise Problem("This invoice was already paid")
    if how not in ("card", "cash", "transfer", "insurer"):
        raise Problem("How was it paid?")
    db.update(conn, "invoices", id, paid_on=str(today or date.today()), paid_by=how)


def vat_in(total):
    """The VAT that is part of an amount."""
    return round(total - total / (1 + settings.VAT))


def month(conn, month, out):
    """Write the invoices of a month as CSV, for the bookkeeper. Returns how many there are."""
    rows = conn.execute(f"{WITH_TOTAL} WHERE issued_on LIKE ? GROUP BY invoices.id ORDER BY number", (f"{month}-%",)).fetchall()
    writer = csv.writer(out, delimiter=";", lineterminator="\n")
    writer.writerow(["number", "date", "customer number", "customer", "total", "VAT", "paid on", "paid by"])
    for row in rows:
        writer.writerow([row["number"], row["issued_on"], row["bill_to"], " ".join(row["customer"].split()), f"{row['total'] / 100:.2f}",
                         f"{vat_in(row['total']) / 100:.2f}", row["paid_on"] or "", row["paid_by"] or ""])
    return len(rows)
