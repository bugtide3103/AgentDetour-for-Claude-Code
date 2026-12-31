from datetime import date, datetime

from . import Problem, db, settings

FIELDS = ("name", "phone", "email", "address", "notes")


def clean(form):
    values = {field: (form.get(field) or "").strip() for field in FIELDS}
    if not values["name"] or not values["phone"]:
        raise Problem("A customer needs a name and a phone number")
    if values["email"] and "@" not in values["email"]:
        raise Problem("That email address looks wrong")
    return values


def add(conn, today=None, **form):
    return db.insert(conn, "customers", **clean(form), created_on=str(today or date.today()))


def change(conn, id, **form):
    db.update(conn, "customers", id, **clean(form))


def find(conn, text, limit=50):
    """Look for a name, phone number, email or pet."""
    like = f"%{text.strip()}%"
    return conn.execute(
        """SELECT customers.*, group_concat(pets.name, ', ') AS pets
           FROM customers LEFT JOIN pets ON pets.customer_id = customers.id
           WHERE customers.name LIKE :like OR phone LIKE :like OR email LIKE :like
              OR customers.id IN (SELECT customer_id FROM pets WHERE name LIKE :like OR chip LIKE :like)
           GROUP BY customers.id ORDER BY customers.name COLLATE NOCASE LIMIT :limit""",
        {"like": like, "limit": limit},
    ).fetchall()


def pets(conn, id):
    return conn.execute("SELECT * FROM pets WHERE customer_id = ? ORDER BY died_on IS NOT NULL, name", (id,)).fetchall()


def add_pet(conn, customer_id, name, species, breed="", born_on=None, chip=None):
    db.one(conn, "customers", customer_id)
    if not name.strip():
        raise Problem("The pet needs a name")
    if species not in settings.SPECIES:
        raise Problem(f"Unknown species: {species}")
    chip = (chip or "").replace(" ", "") or None
    if chip and (len(chip) != 15 or not chip.isdigit()):
        raise Problem("A chip number has 15 digits")
    return db.insert(conn, "pets", customer_id=customer_id, name=name.strip(), species=species, breed=breed.strip(),
                     born_on=db.read_date(born_on, "birthday"), chip=chip)


def pet_died(conn, pet_id, day):
    """Keep the record, but stop the reminders and take the pet out of the agenda."""
    day = db.read_date(day) or str(date.today())
    db.update(conn, "pets", pet_id, died_on=day)
    conn.execute("UPDATE appointments SET status = 'cancelled' WHERE pet_id = ? AND status = 'booked'", (pet_id,))


def add_call(conn, customer_id, taken_by, note, now=None):
    db.one(conn, "customers", customer_id)
    if not note.strip():
        raise Problem("The note is empty")
    return db.insert(conn, "calls", customer_id=customer_id, called_at=f"{now or datetime.now():%Y-%m-%d %H:%M}",
                     taken_by=taken_by.strip(), note=note.strip())


def calls(conn, id):
    return conn.execute("SELECT * FROM calls WHERE customer_id = ? ORDER BY called_at DESC", (id,)).fetchall()
