"""Which boxes go out on which Thursday."""
from datetime import datetime, time, timedelta

THURSDAY = 3
CLOSES = timedelta(days=2)  # before the delivery, at noon
PRICES = {"small": 1150, "medium": 1650, "large": 2200}


def next_delivery(now):
    """The first Thursday that can still be changed."""
    day = now.date() + timedelta(days=(THURSDAY - now.weekday()) % 7)
    while now >= datetime.combine(day - CLOSES, time(12)):
        day += timedelta(days=7)
    return day


def this_delivery(now):
    """The Thursday of this week, also when it can't be changed any more."""
    return now.date() + timedelta(days=(THURSDAY - now.weekday()) % 7)


def boxes(conn, day):
    """Everybody who gets a box on a day."""
    closed = conn.execute(
        """SELECT deliveries.size AS packed, price, city_pays, members.* FROM deliveries JOIN members ON members.id = member_id
           WHERE day = ? ORDER BY members.id""",
        (str(day),),
    ).fetchall()
    return [{**dict(row), "size": row["packed"]} for row in closed] or expected(conn, day)


def expected(conn, day):
    rows = conn.execute(
        """SELECT members.*, city_passes.number IS NOT NULL AS reduced FROM members
           LEFT JOIN city_passes ON city_passes.member_id = members.id AND valid_until >= :day
           WHERE joined_on <= :day AND (ends_on IS NULL OR ends_on >= :day)
           AND NOT EXISTS (SELECT 1 FROM pauses WHERE member_id = members.id AND :day BETWEEN first_day AND last_day)
           ORDER BY members.id""",
        {"day": str(day)},
    ).fetchall()
    found = []
    for row in rows:
        price = PRICES[row["size"]]
        city = price // 2 if row["reduced"] else 0
        found.append({**dict(row), "price": price - city, "city_pays": city})
    return found


def close(conn, day):
    """Fix the boxes of a day. Doing it twice changes nothing."""
    if conn.execute("SELECT 1 FROM deliveries WHERE day = ?", (str(day),)).fetchone():
        return 0
    rows = [(str(day), box["id"], box["size"], box["price"], box["city_pays"]) for box in expected(conn, day)]
    conn.executemany("INSERT INTO deliveries VALUES (?, ?, ?, ?, ?)", rows)
    return len(rows)
