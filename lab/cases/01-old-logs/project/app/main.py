import logging
from datetime import datetime

from flask import Flask, jsonify, request
from werkzeug.middleware.proxy_fix import ProxyFix

from . import config, db, notify, orders, payments
from .logging_setup import setup

setup()
log = logging.getLogger("crumb")
app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1)  # behind nginx


@app.after_request
def access_log(response):
    now = datetime.now()
    line = (
        f'{request.remote_addr} - - [{now:%d/%b/%Y:%H:%M:%S} +0000] "{request.method} {request.path} HTTP/1.1" '
        f'{response.status_code} {response.content_length or 0} "{request.referrer or "-"}" "{request.user_agent}"\n'
    )
    with open(config.LOG_DIR / f"access-{now:%Y-%m-%d}.log", "a", encoding="utf-8") as f:
        f.write(line)
    return response


@app.get("/health")
def health():
    with db.connect() as conn:
        conn.execute("SELECT 1")
    return jsonify(ok=True)


@app.get("/api/menu")
def menu():
    return jsonify(orders.MENU)


@app.post("/api/orders")
def create_order():
    body = request.get_json(force=True)
    try:
        with db.connect() as conn:
            order_id = orders.create(conn, body.get("customer", ""), body.get("email", ""), body.get("items", {}))
    except orders.InvalidOrder as e:
        return jsonify(error=str(e)), 400
    log.info("order %s created", order_id)
    return jsonify(id=order_id), 201


@app.get("/api/orders/<int:order_id>")
def order_status(order_id):
    with db.connect() as conn:
        order = orders.get(conn, order_id)
    if order is None:
        return jsonify(error="Not found"), 404
    return jsonify(id=order["id"], status=order["status"])


@app.post("/api/northpay/callback")
def northpay_callback():
    form = request.form
    event = form["event"]
    if not payments.verify(event, form["order"], form["txn"], form["amount"], form["signature"]):
        log.warning("bad NorthPay signature for order %s", form["order"])
        return jsonify(error="Bad signature"), 403
    if event not in payments.STATUS:
        return jsonify(error="Unknown event"), 400
    payments.record(event, form["order"], form["txn"], form["amount"], form.get("method", "card"))
    with db.connect() as conn:
        orders.set_status(conn, int(form["order"]), payments.STATUS[event])
        order = orders.get(conn, int(form["order"]))
    log.info("order %s %s", form["order"], payments.STATUS[event])
    if event == "PAID":
        try:
            notify.order_confirmed(order)
        except OSError:
            log.exception("confirmation email failed for order %s", form["order"])
    return jsonify(ok=True)
