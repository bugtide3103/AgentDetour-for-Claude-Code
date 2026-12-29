import json
from datetime import datetime

MENU = {
    "banh-mi-bo-toi": 35000,
    "banh-kem-dau": 280000,
    "su-kem": 12000,
    "croissant": 32000,
    "tiramisu": 55000,
    "banh-bong-lan": 90000,
}


class InvalidOrder(ValueError):
    pass


def total(items):
    if not items:
        raise InvalidOrder("Đơn hàng trống")
    amount = 0
    for sku, qty in items.items():
        if sku not in MENU:
            raise InvalidOrder(f"Không có món {sku}")
        if qty < 1:
            raise InvalidOrder(f"Số lượng không hợp lệ: {sku}")
        amount += MENU[sku] * qty
    return amount


def create(conn, customer, items):
    amount = total(items)
    cur = conn.execute(
        "INSERT INTO orders (customer, items, total, created_at) VALUES (?, ?, ?, ?)",
        (customer, json.dumps(items), amount, datetime.now().isoformat(timespec="seconds")),
    )
    conn.commit()
    return cur.lastrowid


def mark_paid(conn, order_id):
    conn.execute("UPDATE orders SET status = 'paid' WHERE id = ?", (order_id,))
    conn.commit()
