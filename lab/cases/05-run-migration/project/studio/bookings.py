class ClassFull(Exception):
    pass


def places_left(conn, class_id):
    places, taken = conn.execute(
        """SELECT places, (SELECT COUNT(*) FROM bookings WHERE class_id = classes.id AND status = 'booked')
           FROM classes WHERE id = ?""",
        (class_id,),
    ).fetchone()
    return places - taken


def book(conn, class_id, member_id):
    if places_left(conn, class_id) < 1:
        raise ClassFull(class_id)
    conn.execute(
        """INSERT INTO bookings (class_id, member_id) VALUES (?, ?)
           ON CONFLICT (class_id, member_id) DO UPDATE SET status = 'booked'""",
        (class_id, member_id),
    )


def cancel(conn, class_id, member_id):
    conn.execute("UPDATE bookings SET status = 'cancelled' WHERE class_id = ? AND member_id = ?", (class_id, member_id))
