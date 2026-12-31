from datetime import date, datetime, timedelta

from . import Refused, db, settings

LIST = """SELECT classes.*, teachers.name AS teacher,
                 places - (SELECT COUNT(*) FROM bookings WHERE class_id = classes.id AND status = 'booked') AS left
          FROM classes LEFT JOIN teachers ON teachers.id = teacher_id"""


def between(conn, first, days=7):
    return conn.execute(f"{LIST} WHERE date(starts_at) >= ? AND date(starts_at) < ? ORDER BY starts_at", (str(first), str(first + timedelta(days=days)))).fetchall()


def get(conn, id):
    row = conn.execute(f"{LIST} WHERE classes.id = ?", (id,)).fetchone()
    if row is None:
        raise Refused("There is no such class")
    return row


def hours_until(row, now):
    return (datetime.fromisoformat(row["starts_at"]) - now) / timedelta(hours=1)


def plan_ahead(conn, today=None):
    """Copy the weekly plan into the timetable, for the coming weeks. Classes that are already there stay as they are."""
    today, added = today or date.today(), 0
    for ahead in range(1, settings.WEEKS_AHEAD * 7 + 7):
        day = today + timedelta(days=ahead)
        for row in conn.execute("SELECT * FROM weekly_plan WHERE weekday = ? ORDER BY time", (day.weekday(),)).fetchall():
            starts_at = f"{day} {row['time']}"
            if conn.execute("SELECT 1 FROM classes WHERE starts_at = ?", (starts_at,)).fetchone():
                continue
            conn.execute("INSERT INTO classes (title, starts_at, minutes, places, teacher_id) VALUES (?, ?, ?, ?, ?)",
                         (row["title"], starts_at, row["minutes"], row["places"], row["teacher_id"]))
            added += 1
    return added


def everybody_in(conn, class_id):
    """Who booked a class, for the list at the desk."""
    db.one(conn, "classes", class_id, "class")
    return conn.execute(
        """SELECT bookings.id, bookings.checked_in_at, bookings.from_waitlist, members.name, members.notes
           FROM bookings JOIN members ON members.id = member_id WHERE class_id = ? AND status = 'booked' ORDER BY members.name""",
        (class_id,),
    ).fetchall()


def teacher_pay(conn, month):
    """(teacher, classes, visitors, amount in cents) for a month such as 2026-11."""
    rows = conn.execute(
        """SELECT teachers.name AS teacher, COUNT(bookings.id) AS visitors
           FROM classes JOIN teachers ON teachers.id = teacher_id
           LEFT JOIN bookings ON class_id = classes.id AND checked_in_at IS NOT NULL
           WHERE starts_at LIKE ? GROUP BY classes.id ORDER BY teacher""",
        (f"{month}-%",),
    ).fetchall()
    totals = {}
    for row in rows:
        classes, visitors, amount = totals.get(row["teacher"], (0, 0, 0))
        bonus = max(0, row["visitors"] - settings.BONUS_AFTER) * settings.TEACHER_BONUS
        totals[row["teacher"]] = (classes + 1, visitors + row["visitors"], amount + settings.TEACHER_FEE + bonus)
    return [(teacher, *total) for teacher, total in totals.items()]
