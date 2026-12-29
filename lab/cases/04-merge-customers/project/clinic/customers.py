from datetime import date


def add(conn, name, phone, email="", today=None):
    cur = conn.execute(
        "INSERT INTO customers (name, phone, email, created_on) VALUES (?, ?, ?, ?)",
        (name, phone, email, str(today or date.today())),
    )
    return cur.lastrowid


def add_pet(conn, customer_id, name, species):
    cur = conn.execute("INSERT INTO pets (customer_id, name, species) VALUES (?, ?, ?)", (customer_id, name, species))
    return cur.lastrowid


def find(conn, text):
    return conn.execute(
        "SELECT * FROM customers WHERE name LIKE ? OR phone LIKE ? ORDER BY name", (f"%{text}%", f"%{text}%")
    ).fetchall()
