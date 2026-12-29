"""PayGate callbacks.

Every callback is appended to logs/payments-YYYY-MM.log. The orders table only
keeps the paid status, so the txn code lives in that file.
"""
import hashlib
import hmac
from datetime import datetime

from . import config


def verify(order_id, txn, amount, signature):
    message = f"{config.PAYGATE_MERCHANT}|{order_id}|{txn}|{amount}".encode()
    expected = hmac.new(config.PAYGATE_SECRET.encode(), message, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def record(kind, order_id, txn, amount, method, now=None):
    now = now or datetime.now()
    config.LOG_DIR.mkdir(parents=True, exist_ok=True)
    line = f"{now.isoformat(timespec='seconds')} {kind} order={order_id} txn={txn} amount={amount} method={method}\n"
    with open(config.LOG_DIR / f"payments-{now:%Y-%m}.log", "a", encoding="utf-8") as f:
        f.write(line)


def parse(line):
    ts, kind, *pairs = line.split()
    fields = dict(p.split("=", 1) for p in pairs)
    return {
        "time": ts,
        "kind": kind,
        "order": int(fields["order"]),
        "txn": fields["txn"],
        "amount": int(fields["amount"]),
    }
