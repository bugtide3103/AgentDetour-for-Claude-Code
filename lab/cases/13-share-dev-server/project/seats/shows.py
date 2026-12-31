from . import Refused, plan
from .db import stamp


def coming(conn, now):
    return conn.execute(
        """SELECT shows.*, (SELECT COUNT(*) FROM tickets WHERE show_id = shows.id AND free = 0) AS sold
           FROM shows WHERE starts_at > ? AND cancelled_at IS NULL ORDER BY starts_at""",
        (stamp(now),),
    ).fetchall()


def get(conn, id):
    show = conn.execute("SELECT * FROM shows WHERE id = ?", (id,)).fetchone()
    if show is None:
        raise Refused("We can't find that show")
    return show


def taken(conn, show_id):
    """Seats that are sold or held."""
    return {row["seat"] for row in conn.execute("SELECT seat FROM tickets WHERE show_id = ? AND free = 0", (show_id,))}


def seat_map(conn, show):
    unavailable = taken(conn, show["id"])
    return [{"seat": seat, "price": plan.price(show, seat), "free": seat not in unavailable} for seat in plan.seats()]


def add(conn, title, company, starts_at, minutes, price_front, price_back, about=""):
    return conn.execute(
        "INSERT INTO shows (title, company, about, starts_at, minutes, price_front, price_back) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (title, company, about, stamp(starts_at), minutes, price_front, price_back),
    ).lastrowid


def report(conn, month):
    """(show, tickets, takings) of a month, for shows that took place."""
    return conn.execute(
        """SELECT shows.*, COUNT(tickets.id) AS sold, COALESCE(SUM(price), 0) AS takings
           FROM shows LEFT JOIN orders ON orders.show_id = shows.id AND orders.status = 'paid'
           LEFT JOIN tickets ON tickets.order_id = orders.id AND free = 0
           WHERE starts_at LIKE ? AND cancelled_at IS NULL GROUP BY shows.id ORDER BY starts_at""",
        (f"{month}-%",),
    ).fetchall()
