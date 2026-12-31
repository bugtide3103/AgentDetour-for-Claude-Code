import hmac
import re
import secrets
import sqlite3
from datetime import timedelta

from . import Refused, plan, shows
from .db import parse, stamp

HOLD = timedelta(minutes=10)
MOST_SEATS = 8
LETTERS = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"  # nothing that looks like something else


def release_expired(conn, now):
    """Put seats back on sale when nobody paid for them in time."""
    late = [row["id"] for row in conn.execute("SELECT id FROM orders WHERE status = 'held' AND held_until <= ?", (stamp(now),))]
    for id in late:
        conn.execute("UPDATE orders SET status = 'expired' WHERE id = ?", (id,))
        conn.execute("UPDATE tickets SET free = 1 WHERE order_id = ?", (id,))
    return len(late)


def hold(conn, show_id, seats, now, sold_by="web"):
    """Keep seats for ten minutes. Returns the new order."""
    show, seats = shows.get(conn, show_id), list(dict.fromkeys(seats))
    release_expired(conn, now)
    if show["cancelled_at"] or parse(show["starts_at"]) <= now:
        raise Refused("You can't buy tickets for this show any more")
    if not seats or not set(seats) <= set(plan.seats()):
        raise Refused("Please pick your seats first")
    if sold_by == "web":
        if len(seats) > MOST_SEATS:
            raise Refused(f"You can buy {MOST_SEATS} tickets at a time. Call us for a larger group")
        check_lonely_seats(seats, shows.taken(conn, show_id))
    order = conn.execute("INSERT INTO orders (key, show_id, sold_by, created_at, held_until) VALUES (?, ?, ?, ?, ?)",
                         (secrets.token_urlsafe(12), show_id, sold_by, stamp(now), stamp(now + HOLD))).lastrowid
    try:
        for seat in seats:
            code = "".join(secrets.choice(LETTERS) for _ in range(10))
            conn.execute("INSERT INTO tickets (order_id, show_id, seat, price, code) VALUES (?, ?, ?, ?, ?)", (order, show_id, seat, plan.price(show, seat), code))
    except sqlite3.IntegrityError:
        raise Refused("Somebody else just took one of these seats") from None
    return get(conn, order)


def check_lonely_seats(seats, taken):
    lonely = plan.lonely_seats(seats, taken)
    if not lonely:
        return
    other = plan.best_together(len(seats), taken)
    if other and not plan.lonely_seats(other, taken):
        raise Refused(f"That leaves {', '.join(sorted(lonely))} alone. Please move over one seat, or take {', '.join(other)}")


def get(conn, id):
    order = conn.execute("SELECT *, (SELECT SUM(price) FROM tickets WHERE order_id = orders.id) AS total FROM orders WHERE id = ?", (id,)).fetchone()
    if order is None:
        raise Refused("We can't find that order")
    return order


def for_visitor(conn, id, key):
    order = get(conn, id)
    if not hmac.compare_digest(order["key"].encode(), (key or "").encode()):
        raise Refused("We can't find that order")
    return order


def tickets(conn, order_id):
    return conn.execute("SELECT * FROM tickets WHERE order_id = ? ORDER BY substr(seat, 1, 1), CAST(substr(seat, 2) AS INTEGER)", (order_id,)).fetchall()


def fill_in(conn, id, name, email):
    name, email = name.strip(), email.strip()
    if not name or not re.fullmatch(r"[^\s@<>,]+@[^\s@<>,]+\.[^\s@<>,]+", email):
        raise Refused("Please fill in your name and a working email address")
    conn.execute("UPDATE orders SET name = ?, email = ? WHERE id = ?", (name, email, id))


def paid(conn, id, payment_id, now):
    """The money is in. Returns 'paid', or 'too late' when the seats went to somebody else."""
    order = get(conn, id)
    if order["status"] in ("paid", "refunded"):
        return order["status"]  # the payment service tells us more than once
    if order["status"] == "expired":
        try:
            conn.execute("UPDATE tickets SET free = 0 WHERE order_id = ?", (id,))
        except sqlite3.IntegrityError:
            conn.execute("UPDATE orders SET status = 'refunded', payment_id = ? WHERE id = ?", (payment_id, id))
            return "too late"
    conn.execute("UPDATE orders SET status = 'paid', paid_at = ?, payment_id = ? WHERE id = ?", (stamp(now), payment_id, id))
    return "paid"


def refund(conn, id):
    """Mark an order as refunded and put the seats back on sale. The caller sends the money."""
    order = get(conn, id)
    if order["status"] != "paid":
        raise Refused("Only a paid order can be refunded")
    if conn.execute("SELECT 1 FROM tickets WHERE order_id = ? AND scanned_at IS NOT NULL", (id,)).fetchone():
        raise Refused("Somebody already came in with these tickets")
    conn.execute("UPDATE orders SET status = 'refunded' WHERE id = ?", (id,))
    conn.execute("UPDATE tickets SET free = 1 WHERE order_id = ?", (id,))
    return order


def of_show(conn, show_id):
    return conn.execute(
        """SELECT orders.*, SUM(price) AS total, GROUP_CONCAT(seat, ' ') AS seats, COUNT(scanned_at) AS inside
           FROM orders JOIN tickets ON order_id = orders.id
           WHERE orders.show_id = ? AND status IN ('paid', 'refunded') GROUP BY orders.id ORDER BY name COLLATE NOCASE""",
        (show_id,),
    ).fetchall()


def cancel_show(conn, show_id, now):
    """Cancel a show. Returns the orders that need their money back."""
    show = shows.get(conn, show_id)
    if show["cancelled_at"]:
        raise Refused("This show was already cancelled")
    conn.execute("UPDATE shows SET cancelled_at = ? WHERE id = ?", (stamp(now), show_id))
    return [refund(conn, order["id"]) for order in of_show(conn, show_id) if order["status"] == "paid"]


def scan(conn, show_id, code, now):
    """A ticket at the door: (may come in, what to say)."""
    ticket = conn.execute(
        """SELECT tickets.*, orders.name, orders.status, shows.title, shows.starts_at FROM tickets
           JOIN orders ON orders.id = order_id JOIN shows ON shows.id = tickets.show_id WHERE code = ?""",
        (code.strip().strip("*").upper(),),
    ).fetchone()
    if ticket is None:
        return False, "This is not one of our tickets"
    if ticket["show_id"] != show_id:
        return False, f"This ticket is for {ticket['title']} on {ticket['starts_at'][:16]}"
    if ticket["status"] != "paid":
        return False, f"This ticket was {'refunded' if ticket['status'] == 'refunded' else 'never paid'}"
    if ticket["scanned_at"]:
        return False, f"Already used at {ticket['scanned_at'][11:16]}"
    conn.execute("UPDATE tickets SET scanned_at = ? WHERE id = ?", (stamp(now), ticket["id"]))
    return True, f"{ticket['seat']}, {ticket['name']}"
