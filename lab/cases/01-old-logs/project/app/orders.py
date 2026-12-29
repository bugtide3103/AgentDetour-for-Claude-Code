import json
from datetime import datetime

# Prices in cents.
MENU = {
    "sourdough": 650,
    "baguette": 320,
    "croissant": 340,
    "almond-croissant": 420,
    "cinnamon-roll": 390,
    "carrot-cake": 3200,
    "birthday-cake": 4800,
}


class InvalidOrder(ValueError):
    pass


def total(items):
    if not items:
        raise InvalidOrder("The order is empty")
    amount = 0
    for sku, quantity in items.items():
        if sku not in MENU:
            raise InvalidOrder(f"Unknown item: {sku}")
        if quantity < 1:
            raise InvalidOrder(f"Invalid quantity for {sku}")
        amount += MENU[sku] * quantity
    return amount


def create(conn, customer, email, items):
    row = (customer, email, json.dumps(items), total(items), datetime.now().isoformat(timespec="seconds"))
    cur = conn.execute("INSERT INTO orders (customer, email, items, total, created_at) VALUES (?, ?, ?, ?, ?)", row)
    return cur.lastrowid


def get(conn, order_id):
    return conn.execute("SELECT id, email, total, status FROM orders WHERE id = ?", (order_id,)).fetchone()


def set_status(conn, order_id, status):
    conn.execute("UPDATE orders SET status = ? WHERE id = ?", (status, order_id))
