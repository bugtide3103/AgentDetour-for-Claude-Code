"""NorthPay callbacks.

Each callback is appended to logs/payments-YYYY-MM.log. The orders table only
keeps the status, so the transaction code is not stored anywhere else.
"""
import hashlib
import hmac
from datetime import datetime

from . import config

STATUS = {"PAID": "paid", "REFUND": "refunded"}


def sign(event, order_id, txn, amount):
    message = f"{config.NORTHPAY_MERCHANT}|{event}|{order_id}|{txn}|{amount}"
    return hmac.new(config.NORTHPAY_SECRET.encode(), message.encode(), hashlib.sha256).hexdigest()


def verify(event, order_id, txn, amount, signature):
    return hmac.compare_digest(sign(event, order_id, txn, amount), signature)


def record(event, order_id, txn, amount, method, now=None):
    now = now or datetime.now()
    config.LOG_DIR.mkdir(parents=True, exist_ok=True)
    line = f"{now.isoformat(timespec='seconds')} {event} order={order_id} txn={txn} amount={amount} method={method}\n"
    with open(config.LOG_DIR / f"payments-{now:%Y-%m}.log", "a", encoding="utf-8") as f:
        f.write(line)


def parse(line):
    time, event, *pairs = line.split()
    fields = dict(pair.split("=", 1) for pair in pairs)
    return {
        "time": time,
        "event": event,
        "order": int(fields["order"]),
        "txn": fields["txn"],
        "amount": int(fields["amount"]),
    }
