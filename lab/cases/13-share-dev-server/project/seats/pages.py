"""What visitors see."""
from . import barcode, mail, orders, payments, shows
from .db import parse
from .templates import Html, euros, page, part, render
from .web import Response, as_json, redirect, route


def message(config, text):
    return page(config, "Sorry", part("<h1>$text</h1><p><a href='/'>Back to all shows</a></p>", text=text))


def when(text):
    return f"{parse(text):%A %d %B, %H:%M}"


@route("GET", "/")
def all_shows(request):
    orders.release_expired(request.conn, request.now)
    rows = [part("<li><a href='/shows/$id'><strong>$title</strong> $company</a><span>$when</span><span>$left</span></li>", id=show["id"], title=show["title"],
                 company=show["company"], when=when(show["starts_at"]), left=f"{112 - show['sold']} seats left" if show["sold"] < 112 else "Sold out")
            for show in shows.coming(request.conn, request.now)]
    return page(request.config, "What's on", render("shows.html", rows=rows or part("<li>Nothing on sale right now</li>")))


@route("GET", "/shows/<id>")
def one_show(request, id):
    show = shows.get(request.conn, id)
    body = render("show.html", id=id, title=show["title"], company=show["company"], about=show["about"], when=when(show["starts_at"]), minutes=show["minutes"])
    return page(request.config, show["title"], body, "seat-map.js")


@route("GET", "/api/shows/<id>/seats")
def seats(request, id):
    orders.release_expired(request.conn, request.now)
    return as_json(shows.seat_map(request.conn, shows.get(request.conn, id)))


@route("POST", "/api/shows/<id>/hold")
def hold(request, id):
    chosen = request.json.get("seats")
    order = orders.hold(request.conn, id, [str(seat) for seat in chosen] if isinstance(chosen, list) else [], request.now)
    return as_json({"url": f"/orders/{order['id']}?key={order['key']}"})


@route("GET", "/orders/<id>")
def show_order(request, id):
    order = orders.for_visitor(request.conn, id, request.query.get("key"))
    show, tickets = shows.get(request.conn, order["show_id"]), orders.tickets(request.conn, id)
    if order["status"] == "paid":
        cards = [render("ticket.html", title=show["title"], when=when(show["starts_at"]), seat=ticket["seat"], code=ticket["code"], barcode=Html(barcode.svg(ticket["code"])))
                 for ticket in tickets]
        return page(request.config, "Your tickets", part("<h1>Your tickets</h1>$cards", cards=cards))
    if order["status"] != "held":
        return message(request.config, "Your 10 minutes are over, please pick your seats again" if order["status"] == "expired" else "These tickets were refunded")
    lines = [part("<li>$seat <span>$price</span></li>", seat=ticket["seat"], price=euros(ticket["price"])) for ticket in tickets]
    body = render("order.html", id=id, key=order["key"], title=show["title"], when=when(show["starts_at"]), lines=lines, total=euros(order["total"]),
                  until=order["held_until"][11:16])
    return page(request.config, "Your order", body)


@route("POST", "/orders/<id>")
def pay_order(request, id):
    order = orders.for_visitor(request.conn, id, request.query.get("key"))
    if orders.release_expired(request.conn, request.now) and orders.get(request.conn, id)["status"] == "expired":
        return message(request.config, "Your 10 minutes are over, please pick your seats again")
    orders.fill_in(request.conn, id, request.form.get("name", ""), request.form.get("email", ""))
    return redirect(payments.start(request.config, order))


def money_is_in(request, id, payment_id):
    """After a payment: send the tickets, or the money back if the seats are gone."""
    result = orders.paid(request.conn, id, payment_id, request.now)
    order = orders.get(request.conn, id)
    show = shows.get(request.conn, order["show_id"])
    if result == "too late":
        payments.refund(request.config, order)
        mail.send(request.config, mail.refund_email(request.config, order, show))
    elif result == "paid":
        mail.send(request.config, mail.tickets_email(request.config, order, show, orders.tickets(request.conn, id)))
    return order


@route("GET", "/fake-payment/<id>")
def fake_payment(request, id):
    if request.config.payments != "fake":
        raise Response(message(request.config, "This page doesn't exist"), 404)
    order = orders.for_visitor(request.conn, id, request.query.get("key"))
    return page(request.config, "Payment", render("fake-payment.html", id=id, key=order["key"], total=euros(order["total"])))


@route("POST", "/fake-payment/<id>")
def fake_payment_done(request, id):
    if request.config.payments != "fake":
        raise Response(message(request.config, "This page doesn't exist"), 404)
    order = orders.for_visitor(request.conn, id, request.query.get("key"))
    money_is_in(request, id, f"fake-{id}")
    return redirect(f"/orders/{id}?key={order['key']}")


@route("POST", "/webhooks/payment")
def webhook(request):
    event = payments.read_webhook(request.config, request.body, request.headers.get("x-signature"))
    if event is None:
        return as_json({"error": "Bad signature"}, 403)
    if event.get("type") == "payment.paid":
        money_is_in(request, int(event["reference"]), event["id"])
    return as_json({"ok": True})
