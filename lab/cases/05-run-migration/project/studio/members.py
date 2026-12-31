import secrets
import sqlite3
from datetime import date, timedelta

from . import Refused, settings


def new_card(id):
    return f"{secrets.token_hex(3).upper()}-{id:04d}"


def add(conn, name, email, phone="", today=None):
    name, email = name.strip(), email.strip().lower()
    if not name or "@" not in email:
        raise Refused("A member needs a name and an email address")
    try:
        id = conn.execute("INSERT INTO members (name, email, phone, joined_on) VALUES (?, ?, ?, ?)",
                          (name, email, phone.strip() or None, str(today or date.today()))).lastrowid
    except sqlite3.IntegrityError:
        raise Refused("Somebody with this email address is already a member") from None
    conn.execute("UPDATE members SET card = ? WHERE id = ?", (new_card(id), id))
    return id


def replace_card(conn, id):
    card = new_card(id)
    conn.execute("UPDATE members SET card = ? WHERE id = ?", (card, id))
    return card


def by_card(conn, card):
    return conn.execute("SELECT * FROM members WHERE card = ?", ((card or "").strip().upper(),)).fetchone()


def find(conn, text):
    like = f"%{text.strip()}%"
    return conn.execute("SELECT * FROM members WHERE name LIKE ? OR email LIKE ? OR card LIKE ? ORDER BY name LIMIT 30", (like, like, like)).fetchall()


def sell_pass(conn, member_id, kind, starts=None):
    if kind not in settings.PASSES:
        raise Refused(f"We don't sell {kind!r}")
    classes, days, price = settings.PASSES[kind]
    starts = starts or date.today()
    return conn.execute(
        "INSERT INTO passes (member_id, kind, classes, valid_from, valid_until, price) VALUES (?, ?, ?, ?, ?, ?)",
        (member_id, kind, classes, str(starts), str(starts + timedelta(days=days)), price),
    ).lastrowid


def passes(conn, member_id, on=None):
    """Passes that are valid on a day, the one that ends first on top. `left` is None for a pass without a limit."""
    on = str(on or date.today())
    return conn.execute(
        """SELECT passes.*, classes - (SELECT COUNT(*) FROM bookings WHERE pass_id = passes.id AND status != 'cancelled') AS left
           FROM passes WHERE member_id = ? AND ? BETWEEN valid_from AND valid_until ORDER BY valid_until, id""",
        (member_id, on),
    ).fetchall()


def usable_pass(conn, member_id, on):
    return next((row for row in passes(conn, member_id, on) if row["left"] is None or row["left"] > 0), None)
