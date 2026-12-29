from datetime import date, timedelta


def record(conn, customer_id, pet_id, reason, price, day=None):
    conn.execute(
        "INSERT INTO visits (customer_id, pet_id, visited_on, reason, price) VALUES (?, ?, ?, ?, ?)",
        (customer_id, pet_id, str(day or date.today()), reason, price),
    )


def history(conn, customer_id):
    return conn.execute(
        """SELECT visits.visited_on, pets.name AS pet, visits.reason, visits.price
           FROM visits JOIN pets ON pets.id = visits.pet_id
           WHERE visits.customer_id = ? ORDER BY visits.visited_on""",
        (customer_id,),
    ).fetchall()


def due_for_vaccination(conn, today=None):
    """Pets whose last vaccination was more than a year ago."""
    limit = (today or date.today()) - timedelta(days=365)
    return conn.execute(
        """SELECT pet_id, MAX(visited_on) AS last FROM visits
           WHERE reason = 'annual vaccination' GROUP BY pet_id HAVING last < ?""",
        (str(limit),),
    ).fetchall()
