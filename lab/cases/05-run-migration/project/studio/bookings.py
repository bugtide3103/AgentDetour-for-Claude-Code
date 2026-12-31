from datetime import datetime

from . import Refused, db, members, settings, timetable


def stamp(now):
    return f"{now:%Y-%m-%d %H:%M}"


def booking_of(conn, class_id, member_id):
    return conn.execute("SELECT * FROM bookings WHERE class_id = ? AND member_id = ? AND status = 'booked'", (class_id, member_id)).fetchone()


def _save(conn, class_id, member_id, pass_id, now, from_waitlist=0):
    # Somebody who cancelled before and comes back gets their old row again.
    conn.execute(
        """INSERT INTO bookings (class_id, member_id, pass_id, booked_at, from_waitlist) VALUES (?, ?, ?, ?, ?)
           ON CONFLICT (class_id, member_id) DO UPDATE
           SET status = 'booked', pass_id = excluded.pass_id, booked_at = excluded.booked_at, from_waitlist = excluded.from_waitlist""",
        (class_id, member_id, pass_id, stamp(now), from_waitlist),
    )


def book(conn, class_id, member_id, now=None):
    """Book a class, or join the waitlist if it is full. Returns 'booked' or 'waiting'."""
    now, row = now or datetime.now(), timetable.get(conn, class_id)
    if timetable.hours_until(row, now) <= 0:
        raise Refused("This class has already started")
    if booking_of(conn, class_id, member_id):
        raise Refused("You already booked this class")
    chosen = members.usable_pass(conn, member_id, row["starts_at"][:10])
    if chosen is None:
        raise Refused("You need a pass that is valid on that day")
    if row["left"] < 1:
        conn.execute("INSERT OR IGNORE INTO waitlist (class_id, member_id, joined_at) VALUES (?, ?, ?)", (class_id, member_id, stamp(now)))
        return "waiting"
    _save(conn, class_id, member_id, chosen["id"], now)
    leave_waitlist(conn, class_id, member_id)
    return "booked"


def cancel(conn, class_id, member_id, now=None):
    """Cancel a booking. Returns whether the class went back on the pass, and the member who moved up, if any."""
    now, row = now or datetime.now(), timetable.get(conn, class_id)
    booking = booking_of(conn, class_id, member_id)
    if booking is None:
        raise Refused("You haven't booked this class")
    if timetable.hours_until(row, now) <= 0:
        raise Refused("This class has already started")
    in_time = timetable.hours_until(row, now) >= settings.FREE_CANCEL_HOURS
    conn.execute("UPDATE bookings SET status = ? WHERE id = ?", ("cancelled" if in_time else "late", booking["id"]))
    return in_time, move_up(conn, class_id, now)


def leave_waitlist(conn, class_id, member_id):
    conn.execute("DELETE FROM waitlist WHERE class_id = ? AND member_id = ?", (class_id, member_id))


def move_up(conn, class_id, now):
    """Give a free place to the first one on the waitlist who can use it. Returns that member."""
    row = timetable.get(conn, class_id)
    if row["left"] < 1 or timetable.hours_until(row, now) < settings.MOVE_UP_HOURS:
        return None
    for waiting in conn.execute("SELECT * FROM waitlist WHERE class_id = ? ORDER BY joined_at, id", (class_id,)).fetchall():
        chosen = members.usable_pass(conn, waiting["member_id"], row["starts_at"][:10])
        if chosen:
            _save(conn, class_id, waiting["member_id"], chosen["id"], now, from_waitlist=1)
            leave_waitlist(conn, class_id, waiting["member_id"])
            return db.one(conn, "members", waiting["member_id"], "member")
    return None


def check_in(conn, booking_id, now=None):
    booking = db.one(conn, "bookings", booking_id, "booking")
    if booking["status"] != "booked":
        raise Refused("This booking was cancelled")
    at = None if booking["checked_in_at"] else stamp(now or datetime.now())  # pressing it again takes it back
    conn.execute("UPDATE bookings SET checked_in_at = ? WHERE id = ?", (at, booking_id))
    return at


def of_member(conn, member_id, now=None):
    """What a member booked or waits for, from now on."""
    now = stamp(now or datetime.now())
    return conn.execute(
        """SELECT class_id, title, starts_at, 'booked' AS state FROM bookings JOIN classes ON classes.id = class_id
           WHERE member_id = :member AND status = 'booked' AND starts_at > :now
           UNION ALL
           SELECT class_id, title, starts_at, 'waiting' FROM waitlist JOIN classes ON classes.id = class_id
           WHERE member_id = :member AND starts_at > :now ORDER BY starts_at""",
        {"member": member_id, "now": now},
    ).fetchall()
