"""The medical record: visits and vaccinations."""
from datetime import date

from . import Problem, db, invoices, settings


def add_months(day, months):
    month = day.month - 1 + months
    year, month = day.year + month // 12, month % 12 + 1
    for last in (day.day, 30, 29, 28):  # 31 January plus one month is the end of February
        try:
            return date(year, month, last)
        except ValueError:
            continue


def vaccinate(conn, pet_id, vaccine, given_on=None):
    if vaccine not in settings.VACCINES:
        raise Problem(f"Unknown vaccine: {vaccine}")
    given_on = given_on or date.today()
    return db.insert(conn, "vaccinations", pet_id=pet_id, vaccine=vaccine, given_on=str(given_on),
                     due_on=str(add_months(given_on, settings.VACCINES[vaccine])))


def record(conn, pet_id, vet, reason, report="", kilos="", services=(), vaccines=(), today=None):
    """Write down a visit, and make the invoice for it. Returns the numbers of the visit and the invoice."""
    today, pet = today or date.today(), db.one(conn, "pets", pet_id)
    if vet not in settings.VETS:
        raise Problem("Which vet was it?")
    if not reason.strip():
        raise Problem("What was the visit for?")
    try:
        grams = round(float(kilos.replace(",", ".")) * 1000) if kilos else None
    except ValueError:
        raise Problem("The weight has to be a number, in kilos") from None
    visit = db.insert(conn, "visits", pet_id=pet_id, vet=vet, visited_on=str(today), reason=reason.strip(), report=report.strip(), grams=grams)
    for vaccine in vaccines:
        vaccinate(conn, pet_id, vaccine, today)
    lines = [invoices.line(code) for code in services] + [invoices.line("vaccine", vaccine) for vaccine in vaccines]
    invoice = invoices.create(conn, pet["customer_id"], lines, visit, today) if lines else None
    conn.execute("UPDATE appointments SET status = 'done' WHERE pet_id = ? AND date(starts_at) = ? AND status IN ('booked', 'here')", (pet_id, str(today)))
    return visit, invoice


def visits(conn, pet_id):
    return conn.execute("SELECT * FROM visits WHERE pet_id = ? ORDER BY visited_on DESC, id DESC", (pet_id,)).fetchall()


def vaccinations(conn, pet_id):
    """The newest one of every vaccine."""
    return conn.execute(
        "SELECT vaccine, MAX(given_on) AS given_on, MAX(due_on) AS due_on FROM vaccinations WHERE pet_id = ? GROUP BY vaccine ORDER BY due_on",
        (pet_id,),
    ).fetchall()


def weight_warning(conn, pet_id):
    """A sentence if the pet lost or gained more than a tenth since the last time, else None."""
    rows = [row for row in visits(conn, pet_id) if row["grams"]][:2]
    if len(rows) < 2:
        return None
    now, before = rows[0]["grams"], rows[1]["grams"]
    if abs(now - before) <= before / 10:
        return None
    return f"{'Gained' if now > before else 'Lost'} {abs(now - before) / 1000:.1f} kg since {rows[1]['visited_on']}"
