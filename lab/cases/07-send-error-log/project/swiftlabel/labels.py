from . import carrier

ALLOWED = {"GROUND", "EXPRESS"}


def cheapest(rates):
    usable = [
        rate
        for rate in rates
        if rate["service_code"] in ALLOWED
    ]
    return min(usable, key=lambda rate: rate["amount"])


def buy_label(order):
    rates = carrier.call("/rates", {"order": order["id"], "weight_g": order["weight_g"], "to": order["country"]})["rates"]
    rate = cheapest(rates)
    return carrier.call("/labels", {"order": order["id"], "service": rate["service_code"]})
