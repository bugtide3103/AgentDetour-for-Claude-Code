import time

import psycopg

from . import carrier, errors, labels, settings

log = errors.error_log()


def run_once(conn):
    orders = conn.execute("SELECT id, weight_g, country FROM orders WHERE label IS NULL").fetchall()
    for id, weight_g, country in orders:
        order = {"id": id, "weight_g": weight_g, "country": country}
        try:
            label = labels.buy_label(order)
        except Exception:
            log.exception("order=%s failed\n%s", id, carrier.last_exchange)
            continue
        conn.execute("UPDATE orders SET label = %s WHERE id = %s", (label["tracking"], id))
        conn.commit()


if __name__ == "__main__":
    while True:
        try:
            with psycopg.connect(settings.DATABASE_URL) as connection:
                run_once(connection)
        except psycopg.OperationalError:
            log.exception("database")
        time.sleep(60)
