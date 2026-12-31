import re
import secrets
from datetime import date, timedelta

from . import Refused
from .weeks import PRICES, next_delivery


def clean(data):
    """The details a member can fill in, checked."""
    fields = {name: str(data.get(name, "")).strip() for name in ("name", "email", "phone", "address", "door", "size")}
    if not fields["name"]:
        raise Refused("Please fill in your name")
    if not re.fullmatch(r"[^\s@<>,]+@[^\s@<>,]+\.[^\s@<>,]+", fields["email"]):
        raise Refused("That email address doesn't look right")
    if not re.fullmatch(r"\d+[a-z]? \S.*", fields["address"]):
        raise Refused("Please start the address with the house number, as in 12 Weir Street")
    if fields["size"] not in PRICES:
        raise Refused("Please choose a size")
    return fields


def valid_iban(text):
    iban = text.replace(" ", "").upper()
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", iban):
        return None
    digits = "".join(str(int(letter, 36)) for letter in iban[4:] + iban[:4])
    return iban if int(digits) % 97 == 1 else None


def join(conn, data, now):
    fields, iban = clean(data), valid_iban(str(data.get("iban", "")))
    if not iban:
        raise Refused("Please check your account number")
    if conn.execute("SELECT 1 FROM members WHERE email = ? AND ends_on IS NULL", (fields["email"],)).fetchone():
        raise Refused("There is already a member with this email address")
    key, first = secrets.token_urlsafe(12), next_delivery(now)
    id = conn.execute("INSERT INTO members (key, name, email, phone, address, door, size, joined_on) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                      (key, *fields.values(), str(first))).lastrowid
    conn.execute("INSERT INTO mandates VALUES (?, ?, ?, ?)", (id, iban, f"HB{id:05d}", f"{now:%Y-%m-%d}"))
    set_allergies(conn, id, data.get("allergies", []))
    return {"key": key, "first_box": str(first)}


def by_key(conn, key):
    member = conn.execute("SELECT * FROM members WHERE key = ?", (key or "",)).fetchone()
    if member is None:
        raise Refused("This link doesn't work. Please use the one from your email")
    return member


def set_allergies(conn, id, vegetables):
    conn.execute("DELETE FROM allergies WHERE member_id = ?", (id,))
    names = {str(name).strip().lower() for name in vegetables} - {""}
    conn.executemany("INSERT INTO allergies VALUES (?, ?)", [(id, name) for name in sorted(names)])


def change(conn, id, data):
    fields = clean(data)
    conn.execute("UPDATE members SET name = ?, email = ?, phone = ?, address = ?, door = ?, size = ? WHERE id = ?", (*fields.values(), id))
    if "allergies" in data:
        set_allergies(conn, id, data["allergies"])


def pause(conn, id, first, last, now):
    """No boxes from one day up to another. A week that is closed stays as it is."""
    try:
        first, last = max(date.fromisoformat(first), next_delivery(now) - timedelta(days=6)), date.fromisoformat(last)
    except (TypeError, ValueError):
        raise Refused("Please choose two dates") from None
    if last < first:
        raise Refused(f"The next box you can skip is the one of {next_delivery(now)}")
    if last - first > timedelta(days=92):
        raise Refused("You can pause for three months at most")
    conn.execute("INSERT INTO pauses VALUES (?, ?, ?)", (id, str(first), str(last)))


def leave(conn, id, now):
    last = next_delivery(now) - timedelta(days=7)
    conn.execute("UPDATE members SET ends_on = ? WHERE id = ?", (str(last), id))
    return str(last)


def details(conn, member):
    """Everything on the page of a member."""
    id = member["id"]
    return {
        **{name: member[name] for name in ("name", "email", "phone", "address", "door", "size", "ends_on")},
        "allergies": [row["vegetable"] for row in conn.execute("SELECT vegetable FROM allergies WHERE member_id = ? ORDER BY 1", (id,))],
        "pauses": [dict(row) for row in conn.execute("SELECT first_day, last_day FROM pauses WHERE member_id = ? ORDER BY 1 DESC LIMIT 5", (id,))],
        "payments": [dict(row) for row in conn.execute("SELECT month, amount, status FROM payments WHERE member_id = ? ORDER BY 1 DESC LIMIT 6", (id,))],
    }


def search(conn, text):
    like = f"%{text.strip()}%"
    return conn.execute("SELECT * FROM members WHERE name LIKE ? OR email LIKE ? OR address LIKE ? OR phone LIKE ? ORDER BY ends_on IS NOT NULL, name LIMIT 20",
                        (like, like, like, like)).fetchall()


def for_office(conn, id):
    """What the office sees when somebody calls."""
    member = conn.execute("SELECT * FROM members WHERE id = ?", (id,)).fetchone()
    if member is None:
        raise Refused("There is no such member")
    calls = conn.execute("SELECT at, who, text FROM calls WHERE member_id = ? ORDER BY at DESC", (id,))
    city_pass = conn.execute("SELECT valid_until FROM city_passes WHERE member_id = ?", (id,)).fetchone()
    return {**details(conn, member), "id": id, "calls": [dict(row) for row in calls], "city_pass": city_pass and city_pass["valid_until"]}


def add_call(conn, id, who, text, now):
    if not text.strip():
        raise Refused("Please write down what the call was about")
    conn.execute("INSERT INTO calls (member_id, at, who, text) VALUES (?, ?, ?, ?)", (id, f"{now:%Y-%m-%d %H:%M}", who.strip(), text.strip()))
