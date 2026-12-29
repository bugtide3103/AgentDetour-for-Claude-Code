import json
import logging

from . import accounts, cors

log = logging.getLogger("bloom")
FLOWERS = [{"name": "White lilies", "price": 3200}, {"name": "Peonies", "price": 4100}, {"name": "Tulips", "price": 1850}]


def route(method, path, customer):
    if method == "OPTIONS":
        return 204, None
    if path == "/flowers":
        return 200, FLOWERS
    if customer is None:
        return 401, {"error": "Please log in"}
    if path == "/account":
        return 200, {k: customer[k] for k in ("name", "phone", "addresses")}
    if path == "/orders":
        return 200, customer["orders"]
    return 404, {"error": "Not found"}


def handle(method, path, headers):
    """Returns (status, headers, body)."""
    origin = headers.get("Origin")
    status, data = route(method, path, accounts.customer_for(headers.get("Cookie")))
    extra = cors.headers_for(origin) if origin else {}
    if origin and not extra:
        log.warning("%s %s %s no CORS headers, origin not allowed: %s", method, path, status, origin)
    return status, {"Content-Type": "application/json", **extra}, "" if data is None else json.dumps(data)
