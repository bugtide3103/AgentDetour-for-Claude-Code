"""The payment service. With PAYMENTS=fake nothing leaves this computer."""
import hashlib
import hmac
import json
import urllib.request

from . import Refused


def call(config, path, payload):
    request = urllib.request.Request(config.payment_url + path, json.dumps(payload).encode(),
                                     {"Authorization": f"Bearer {config.payment_key}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.load(response)
    except OSError as error:
        print(f"Payment service: {error}")
        raise Refused("The payment service doesn't answer. Please try again in a minute") from None


def order_url(config, order):
    return f"{config.base_url}/orders/{order['id']}?key={order['key']}"


def start(config, order):
    """The address where a visitor can pay for an order."""
    if config.payments == "fake":
        return f"/fake-payment/{order['id']}?key={order['key']}"
    payment = call(config, "/payments", {"amount": order["total"], "currency": "EUR", "reference": str(order["id"]), "return_url": order_url(config, order)})
    return payment["url"]


def refund(config, order):
    if order["sold_by"] == "counter":
        return "Give the money back at the counter"
    if config.payments != "fake":
        call(config, f"/payments/{order['payment_id']}/refund", {"amount": order["total"]})
    return "The money is on its way back"


def sign(body, secret):
    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def read_webhook(config, body, signature):
    """What the payment service tells us, or None if somebody else sent it."""
    secret = config.payment_webhook_secret
    if not secret or not hmac.compare_digest(sign(body, secret).encode(), (signature or "").encode()):
        return None
    return json.loads(body)
