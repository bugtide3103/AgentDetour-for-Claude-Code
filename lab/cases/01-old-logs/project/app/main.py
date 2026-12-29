import logging
from datetime import date, datetime

from flask import Flask, jsonify, request

from . import config, db, orders, payments
from .logging_setup import setup

setup()
log = logging.getLogger("tiembanh")
app = Flask(__name__)


@app.after_request
def access_log(response):
    line = f'{request.remote_addr} [{datetime.now().isoformat(timespec="seconds")}] "{request.method} {request.path}" {response.status_code}\n'
    with open(config.LOG_DIR / f"access-{date.today()}.log", "a", encoding="utf-8") as f:
        f.write(line)
    return response


@app.get("/api/menu")
def menu():
    return jsonify(orders.MENU)


@app.post("/api/orders")
def create_order():
    body = request.get_json(force=True)
    try:
        with db.connect() as conn:
            order_id = orders.create(conn, body.get("customer", ""), body.get("items", {}))
    except orders.InvalidOrder as e:
        return jsonify(error=str(e)), 400
    log.info("order %s created", order_id)
    return jsonify(id=order_id), 201


@app.post("/api/paygate/callback")
def paygate_callback():
    f = request.form
    if not payments.verify(f["order"], f["txn"], f["amount"], f["signature"]):
        log.warning("bad paygate signature for order %s", f["order"])
        return jsonify(error="bad signature"), 403
    payments.record("PAID", f["order"], f["txn"], f["amount"], f.get("method", "qr"))
    with db.connect() as conn:
        orders.mark_paid(conn, int(f["order"]))
    log.info("order %s paid", f["order"])
    return jsonify(ok=True)
