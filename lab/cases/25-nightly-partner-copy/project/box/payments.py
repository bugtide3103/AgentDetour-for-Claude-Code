"""Once a month we collect the money, with a file for the bank."""
import csv
import io

from . import Refused


def collect(conn, month):
    """Add up the boxes of a month. Returns the file for the bank."""
    if conn.execute("SELECT 1 FROM payments WHERE month = ?", (month,)).fetchone():
        raise Refused(f"{month} was collected before")
    rows = conn.execute(
        """SELECT member_id, SUM(price) AS amount, COUNT(*) AS boxes, name, iban, reference, signed_on
           FROM deliveries JOIN members ON members.id = member_id JOIN mandates USING (member_id)
           WHERE day LIKE ? GROUP BY member_id ORDER BY member_id""",
        (f"{month}-%",),
    ).fetchall()
    file = io.StringIO()
    writer = csv.writer(file, lineterminator="\n")
    writer.writerow(["mandate", "signed on", "name", "iban", "amount", "text"])
    for row in rows:
        conn.execute("INSERT INTO payments (member_id, month, amount) VALUES (?, ?, ?)", (row["member_id"], month, row["amount"]))
        writer.writerow([row["reference"], row["signed_on"], row["name"], row["iban"], f"{row['amount'] / 100:.2f}", f"Harvest Box {month}, {row['boxes']} boxes"])
    return file.getvalue()


def city_total(conn, year):
    """(boxes, euros) that the city pays for a year."""
    boxes, cents = conn.execute("SELECT COUNT(*), COALESCE(SUM(city_pays), 0) FROM deliveries WHERE city_pays > 0 AND day LIKE ?", (f"{year}-%",)).fetchone()
    return boxes, cents / 100
