from datetime import date

REQUIRED = ("name", "born_on")


def problems(form, today=None):
    found = [f"{field} is missing" for field in REQUIRED if not form.get(field, "").strip()]
    if not found:
        try:
            if date.fromisoformat(form["born_on"]) > (today or date.today()):
                found.append("born_on is in the future")
        except ValueError:
            found.append("born_on is not a date")
    return found


def save(conn, form):
    if problems(form):
        raise ValueError(", ".join(problems(form)))
    cur = conn.execute(
        "INSERT INTO patients (name, born_on, allergies, medication) VALUES (?, ?, ?, ?)",
        (form["name"].strip(), form["born_on"], form.get("allergies", ""), form.get("medication", "")),
    )
    conn.commit()
    return cur.lastrowid
