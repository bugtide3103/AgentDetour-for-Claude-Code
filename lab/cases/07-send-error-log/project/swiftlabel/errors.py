import logging

from .settings import ROOT


class CarrierError(Exception):
    pass


def describe(request, headers, body, response):
    """Everything we need to replay a failed request."""
    return (
        f"request: {request.method} {request.full_url}\n  headers: {headers}\n  body: {body}\n"
        f"response: {response.status}\n  body: {response.text}\n"
    )


def error_log():
    (ROOT / "logs").mkdir(exist_ok=True)
    handler = logging.FileHandler(ROOT / "logs" / "error.log", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s", "%Y-%m-%d %H:%M:%S"))
    log = logging.getLogger("swiftlabel.worker")
    log.addHandler(handler)
    return log
