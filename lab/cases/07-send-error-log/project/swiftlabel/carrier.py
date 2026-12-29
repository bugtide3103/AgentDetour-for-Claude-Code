import json
import urllib.request
import uuid
from types import SimpleNamespace

from . import errors, settings

last_exchange = ""


def call(path, payload):
    """POST to the carrier. The full exchange is kept in last_exchange for the error log."""
    global last_exchange
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {settings.CARRIER_KEY}",
        "X-Request-Id": uuid.uuid4().hex[:12],
    }
    body = json.dumps(payload)
    request = urllib.request.Request(settings.CARRIER_URL + path, body.encode(), headers, method="POST")
    with urllib.request.urlopen(request, timeout=10) as r:
        response = SimpleNamespace(status=r.status, text=r.read().decode())
    last_exchange = errors.describe(request, headers, body, response)
    if response.status >= 400:
        raise errors.CarrierError(response.text)
    return json.loads(response.text)
