from datetime import date, timedelta
from typing import NamedTuple

from .. import Problem, agenda, customers, db, invoices, records, reminders, settings
from .html import area, button, el, field, page, select, table

ROUTES = []
SAY = {"here": "Here", "done": "Done", "cancelled": "Cancel", "missed": "Didn't come", "booked": "Not here after all"}


class Redirect(NamedTuple):
    to: str


def route(method, pattern):
    """Numbers in the address are passed on, in order: /pets/<id>/visits"""
    def register(function):
        ROUTES.append((method, pattern.replace("<id>", r"(\d+)"), function))
        return function
    return register


def first(form, name, default=""):
    return form.get(name, [default])[0]


def values(form, *names):
    return {name: first(form, name) for name in names}


def link(label, href):
    return el("a", " ".join(label.split()) or "?", href=href)


# Agenda -----------------------------------------------------------------------------------------

@route("GET", "/")
def show_agenda(conn, form):
    on = date.fromisoformat(db.read_date(first(form, "day")) or str(date.today()))
    days = el("p", link("Day before", f"/?day={on - timedelta(days=1)}"), " ", link("Today", "/"), " ", link("Day after", f"/?day={on + timedelta(days=1)}"))
    rows = [(row["starts_at"][11:], row["vet"], link(f"{row['pet']} ({row['species']})", f"/pets/{row['pet_id']}"),
             link(row["customer"], f"/customers/{row['customer_id']}"), row["phone"], row["reason"], el("span", row["status"], class_=f"status {row['status']}"),
             [button(SAY[status], f"/appointments/{row['id']}", status=status) for status in agenda.NEXT[row["status"]] if status != "done"])
            for row in agenda.day(conn, on)]
    return page(f"{on:%A %d %B}", days, table(["Time", "Vet", "Pet", "Customer", "Phone", "For", "", ""], rows, "No appointments"))


@route("POST", "/appointments/<id>")
def move_appointment(conn, form, id):
    agenda.move(conn, id, first(form, "status"))
    return Redirect(f"/?day={db.one(conn, 'appointments', id)['starts_at'][:10]}")


@route("POST", "/pets/<id>/appointments")
def book(conn, form, id):
    day = first(form, "day")
    agenda.book(conn, id, first(form, "vet"), f"{day} {first(form, 'time')}", first(form, "reason"))
    return Redirect(f"/?day={day}")


# Customers --------------------------------------------------------------------------------------

@route("GET", "/customers")
def search(conn, form):
    text = first(form, "q")
    rows = [(link(row["name"], f"/customers/{row['id']}"), row["phone"], row["email"], row["pets"] or "") for row in customers.find(conn, text)]
    new = el("p", link("New customer", "/customers/new"))
    return page("Customers", new, table(["Name", "Phone", "Email", "Pets"], rows, f"Nobody found for {text}"), search=text)


def customer_form(action, label, customer=None):
    value = lambda name: customer[name] if customer else ""  # noqa: E731
    return el("form", field("Name", "name", value("name"), required=True), field("Phone", "phone", value("phone"), required=True),
              field("Email", "email", value("email"), "email"), field("Address", "address", value("address")),
              area("Notes", "notes", value("notes")), el("button", label), method="post", action=action)


@route("GET", "/customers/new")
def new_customer(conn, form):
    return page("New customer", customer_form("/customers", "Save"))


@route("POST", "/customers")
def add_customer(conn, form):
    return Redirect(f"/customers/{customers.add(conn, **values(form, *customers.FIELDS))}")


@route("GET", "/customers/<id>")
def show_customer(conn, form, id):
    customer = db.one(conn, "customers", id)
    pets = [(link(pet["name"], f"/pets/{pet['id']}"), pet["species"], pet["breed"], f"died {pet['died_on']}" if pet["died_on"] else "")
            for pet in customers.pets(conn, id)]
    coming = [(row["starts_at"], row["pet"], row["vet"], row["reason"]) for row in agenda.coming(conn, id)]
    bills = [(link(row["number"], f"/invoices/{row['id']}"), row["issued_on"], invoices.euros(row["total"]), row["paid_on"] or "not paid")
             for row in invoices.of_customer(conn, id)]
    calls = [(row["called_at"], row["taken_by"], row["note"]) for row in customers.calls(conn, id)]
    return page(
        " ".join(customer["name"].split()),
        el("p", f"Number {id}, {customer['phone']}, {customer['email'] or 'no email'}"), el("p", customer["address"]), el("p", customer["notes"]),
        el("h2", "Pets"), table(["Name", "Species", "Breed", ""], pets),
        el("details", el("summary", "New pet"),
           el("form", field("Name", "name", required=True), select("Species", "species", settings.SPECIES), field("Breed", "breed"),
              field("Born on", "born_on", kind="date"), field("Chip", "chip"), el("button", "Save"), method="post", action=f"/customers/{id}/pets")),
        el("h2", "Coming appointments"), table(["When", "Pet", "Vet", "For"], coming),
        el("h2", "Invoices"), table(["Number", "Date", "Total", "Paid"], bills),
        el("h2", "Phone notes"), table(["When", "Who", "Note"], calls),
        el("form", field("Your name", "taken_by"), area("Note", "note"), el("button", "Add note"), method="post", action=f"/customers/{id}/calls"),
        el("details", el("summary", "Change name, phone or address"), customer_form(f"/customers/{id}", "Save", customer)))


@route("POST", "/customers/<id>")
def change_customer(conn, form, id):
    customers.change(conn, id, **values(form, *customers.FIELDS))
    return Redirect(f"/customers/{id}")


@route("POST", "/customers/<id>/calls")
def add_call(conn, form, id):
    customers.add_call(conn, id, first(form, "taken_by"), first(form, "note"))
    return Redirect(f"/customers/{id}")


@route("POST", "/customers/<id>/pets")
def add_pet(conn, form, id):
    return Redirect(f"/pets/{customers.add_pet(conn, id, **values(form, 'name', 'species', 'breed', 'born_on', 'chip'))}")


# Pets -------------------------------------------------------------------------------------------

@route("GET", "/pets/<id>")
def show_pet(conn, form, id):
    pet = db.one(conn, "pets", id)
    owner = db.one(conn, "customers", pet["customer_id"])
    facts = [pet["species"], pet["breed"], pet["born_on"] and f"born {pet['born_on']}", pet["chip"] and f"chip {pet['chip']}", pet["died_on"] and f"died {pet['died_on']}"]
    policies = conn.execute("SELECT * FROM insurance WHERE pet_id = ?", (id,)).fetchall()
    warning = records.weight_warning(conn, id)
    day = date.fromisoformat(db.read_date(first(form, "day")) or str(date.today() + timedelta(days=1)))
    history = [(row["visited_on"], row["vet"], row["reason"], f"{row['grams'] / 1000:.1f} kg" if row["grams"] else "", row["report"]) for row in records.visits(conn, id)]
    return page(
        pet["name"],
        el("p", ", ".join(fact for fact in facts if fact), ". Belongs to ", link(owner["name"], f"/customers/{owner['id']}")),
        [el("p", f"Insured with {row['company']}, policy {row['policy']}") for row in policies],
        warning and el("p", warning, class_="problem"),
        el("h2", "Vaccinations"), table(["Vaccine", "Given", "Protects until"], [tuple(row) for row in records.vaccinations(conn, id)]),
        el("h2", "Record"), table(["Date", "Vet", "For", "Weight", "Report"], history, "No visits yet"),
        not pet["died_on"] and [
            el("h2", "New appointment"),
            el("form", field("Day", "day", day, "date"), el("button", "Show free times"), action=f"/pets/{id}"),
            [el("p", f"{vet}: ", ", ".join(agenda.free_times(conn, vet, day)) or "nothing free") for vet in settings.VETS],
            el("form", el("input", type="hidden", name="day", value=day), select("Vet", "vet", settings.VETS), field("Time", "time", kind="time", required=True),
               field("For", "reason", required=True), el("button", "Book"), method="post", action=f"/pets/{id}/appointments"),
            el("details", el("summary", "Write a report"),
               el("form", select("Vet", "vet", settings.VETS), field("For", "reason", required=True), field("Weight in kilos", "kilos"), area("Report", "report"),
                  el("fieldset", el("legend", "What was done"),
                     [el("label", el("input", type="checkbox", name="services", value=code), f" {name}, {invoices.euros(price)}")
                      for code, (name, price) in settings.SERVICES.items() if code != "vaccine"]),
                  el("fieldset", el("legend", "Vaccinations"),
                     [el("label", el("input", type="checkbox", name="vaccines", value=name), f" {name}") for name in settings.VACCINES]),
                  el("button", "Save and make the invoice"), method="post", action=f"/pets/{id}/visits")),
            el("details", el("summary", "The pet died"),
               el("form", field("On", "day", date.today(), "date"), el("button", "Save"), method="post", action=f"/pets/{id}/died"))])


@route("POST", "/pets/<id>/visits")
def add_visit(conn, form, id):
    _, invoice = records.record(conn, id, **values(form, "vet", "reason", "report", "kilos"), services=form.get("services", []), vaccines=form.get("vaccines", []))
    return Redirect(f"/invoices/{invoice}" if invoice else f"/pets/{id}")


@route("POST", "/pets/<id>/died")
def pet_died(conn, form, id):
    customers.pet_died(conn, id, first(form, "day"))
    return Redirect(f"/pets/{id}")


# Invoices ---------------------------------------------------------------------------------------

@route("GET", "/invoices")
def unpaid(conn, form):
    rows = [(link(row["number"], f"/invoices/{row['id']}"), row["issued_on"], link(row["customer"], f"/customers/{row['bill_to']}"), invoices.euros(row["total"]),
             el("span", "late", class_="problem") if invoices.is_late(row) else "") for row in invoices.unpaid(conn)]
    return page("Unpaid invoices", table(["Number", "Date", "Customer", "Total", ""], rows, "Everything is paid"))


@route("GET", "/invoices/<id>")
def show_invoice(conn, form, id):
    invoice = invoices.get(conn, id)
    customer = db.one(conn, "customers", invoice["bill_to"])
    paid = f"Paid on {invoice['paid_on']} by {invoice['paid_by']}" if invoice["paid_on"] else [
        button(f"Paid by {how}", f"/invoices/{id}/paid", how=how) for how in ("card", "cash", "transfer", "insurer")]
    return page(
        f"Invoice {invoice['number']}",
        el("p", link(customer["name"], f"/customers/{customer['id']}"), el("br"), customer["address"]), el("p", invoice["issued_on"]),
        table(["", "Price"], [(row["text"], invoices.euros(row["price"])) for row in invoices.lines_of(conn, id)]),
        el("p", el("strong", f"Total {invoices.euros(invoice['total'])}"), f", of which VAT {invoices.euros(invoices.vat_in(invoice['total']))}"), el("div", paid))


@route("POST", "/invoices/<id>/paid")
def pay(conn, form, id):
    invoices.pay(conn, id, first(form, "how"))
    return Redirect(f"/invoices/{id}")


# Reminders --------------------------------------------------------------------------------------

@route("GET", "/reminders")
def show_reminders(conn, form):
    letters = reminders.letters(conn)
    if not letters:
        return page("Reminders", el("p", "Nobody needs a letter this week."))
    return page(
        "Reminders",
        el("div", el("p", f"{len(letters)} letters. Print this page first."), button("Sent", "/reminders"), class_="screen"),
        [el("article", el("p", " ".join(name.split()), el("br"), address), el("p", "It is almost time for a new vaccination:"),
            el("ul", (el("li", f"{pet}: {vaccine}, before {due}") for pet, vaccine, due in pets)),
            el("p", "Call us on 555 020 4400 for an appointment."), class_="letter") for _, name, address, pets in letters])


@route("POST", "/reminders")
def reminders_sent(conn, form):
    if not reminders.mark_sent(conn):
        raise Problem("There were no letters to send")
    return Redirect("/reminders")
