"""Letters about vaccinations that run out."""
from datetime import date, timedelta
from itertools import groupby

from . import db, settings


def due(conn, today=None):
    """Vaccinations that run out soon, or did in the last year, and that nobody got a letter about lately."""
    today = today or date.today()
    return conn.execute(
        """SELECT customers.id AS customer_id, customers.name AS customer, customers.address, pets.id AS pet_id, pets.name AS pet,
                  vaccine, MAX(due_on) AS due_on
           FROM vaccinations JOIN pets ON pets.id = vaccinations.pet_id JOIN customers ON customers.id = pets.customer_id
           WHERE pets.died_on IS NULL
             AND NOT EXISTS (SELECT 1 FROM reminders WHERE reminders.pet_id = pets.id AND reminders.vaccine = vaccinations.vaccine AND sent_on > :lately)
           GROUP BY pets.id, vaccine HAVING MAX(due_on) BETWEEN :from AND :to
           ORDER BY customers.name COLLATE NOCASE, customers.id, pets.name, due_on""",
        {"lately": str(today - timedelta(days=settings.REMIND_AGAIN_AFTER)), "from": str(today - timedelta(days=365)),
         "to": str(today + timedelta(days=settings.REMIND_DAYS_AHEAD))},
    ).fetchall()


def letters(conn, today=None):
    """One letter for every customer: (customer number, name, address, [(pet, vaccine, date)])."""
    found = []
    for id, rows in groupby(due(conn, today), key=lambda row: row["customer_id"]):
        rows = list(rows)
        found.append((id, rows[0]["customer"], rows[0]["address"], [(row["pet"], row["vaccine"], row["due_on"]) for row in rows]))
    return found


def mark_sent(conn, today=None):
    rows = due(conn, today)
    for row in rows:
        db.insert(conn, "reminders", customer_id=row["customer_id"], pet_id=row["pet_id"], vaccine=row["vaccine"], sent_on=str(today or date.today()))
    return len(rows)
