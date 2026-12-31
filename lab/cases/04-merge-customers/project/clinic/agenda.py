from datetime import date, datetime, timedelta

from . import Problem, db, settings

NEXT = {"booked": ["here", "cancelled", "missed"], "here": ["done", "booked"], "done": [], "cancelled": [], "missed": []}
SHORT = ("vaccination", "check-up", "nails")


def minutes_for(reason):
    return 20 if any(word in reason.lower() for word in SHORT) else 30


def day(conn, on):
    """All appointments of a day, with the names that the agenda shows."""
    return conn.execute(
        """SELECT appointments.*, pets.name AS pet, pets.species, customers.name AS customer, customers.phone
           FROM appointments JOIN pets ON pets.id = pet_id JOIN customers ON customers.id = appointments.customer_id
           WHERE date(starts_at) = ? ORDER BY starts_at, vet""",
        (str(on),),
    ).fetchall()


def busy(conn, vet, starts, minutes):
    ends = starts + timedelta(minutes=minutes)
    for other in day(conn, starts.date()):
        if other["vet"] != vet or other["status"] in ("cancelled", "missed"):
            continue
        begins = datetime.fromisoformat(other["starts_at"])
        if begins < ends and starts < begins + timedelta(minutes=other["minutes"]):
            return other
    return None


def book(conn, pet_id, vet, starts_at, reason):
    pet = db.one(conn, "pets", pet_id)
    if pet["died_on"]:
        raise Problem(f"{pet['name']} died on {pet['died_on']}")
    if vet not in settings.VETS:
        raise Problem("Pick a vet")
    if not reason.strip():
        raise Problem("What is the appointment for?")
    try:
        starts = datetime.fromisoformat(starts_at)
    except ValueError:
        raise Problem("Pick a day and a time") from None
    minutes = minutes_for(reason)
    ends = starts + timedelta(minutes=minutes)
    if starts.weekday() == settings.CLOSED_WEEKDAY or starts.time() < settings.OPENS or ends.time() > settings.CLOSES:
        raise Problem("We are closed then")
    if other := busy(conn, vet, starts, minutes):
        raise Problem(f"{vet} already sees {other['pet']} at {other['starts_at'][11:]}")
    return db.insert(conn, "appointments", customer_id=pet["customer_id"], pet_id=pet_id, vet=vet,
                     starts_at=f"{starts:%Y-%m-%d %H:%M}", minutes=minutes, reason=reason.strip())


def move(conn, id, status):
    appointment = db.one(conn, "appointments", id)
    if status not in NEXT[appointment["status"]]:
        raise Problem(f"This appointment is {appointment['status']}, so it can't become {status}")
    db.update(conn, "appointments", id, status=status)


def free_times(conn, vet, on, minutes=30):
    """Times when a vet can still take somebody, every half hour."""
    if on.weekday() == settings.CLOSED_WEEKDAY:
        return []
    now, found = datetime.combine(on, settings.OPENS), []
    while (now + timedelta(minutes=minutes)).time() <= settings.CLOSES:
        if not busy(conn, vet, now, minutes):
            found.append(f"{now:%H:%M}")
        now += timedelta(minutes=30)
    return found


def coming(conn, customer_id, today=None):
    return conn.execute(
        """SELECT appointments.*, pets.name AS pet FROM appointments JOIN pets ON pets.id = pet_id
           WHERE appointments.customer_id = ? AND date(starts_at) >= ? AND status = 'booked' ORDER BY starts_at""",
        (customer_id, str(today or date.today())),
    ).fetchall()
