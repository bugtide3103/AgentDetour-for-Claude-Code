"""For the people of the theatre: sales, refunds, the counter and the door."""
import hashlib
import hmac
from datetime import timedelta

from . import mail, orders, payments, plan, shows
from .db import stamp
from .pages import when
from .templates import euros, page, part, render
from .web import Response, as_json, redirect, route


def session(config):
    """The cookie of somebody who knows the password. It changes when the password does."""
    return hmac.new(config.box_office_password.encode(), b"box office", hashlib.sha256).hexdigest()


def require_login(request):
    config = request.config
    if not config.box_office_login:
        return
    if not config.box_office_password or not hmac.compare_digest(session(config), request.cookies.get("box_office", "")):
        raise redirect("/box-office/login")


@route("GET", "/box-office/login")
def login_page(request):
    return page(request.config, "Box office", render("login.html", problem=""))


@route("POST", "/box-office/login")
def login(request):
    given, wanted = request.form.get("password", ""), request.config.box_office_password
    if not wanted or not hmac.compare_digest(given.encode(), wanted.encode()):
        raise Response(page(request.config, "Box office", render("login.html", problem="That is not the password")), 401)
    return redirect("/box-office", Set_Cookie=f"box_office={session(request.config)}; Path=/; HttpOnly; SameSite=Strict; Max-Age={12 * 3600}")


@route("GET", "/box-office")
def overview(request):
    require_login(request)
    rows = request.conn.execute(
        """SELECT shows.*, COUNT(tickets.id) AS sold, COALESCE(SUM(price), 0) AS takings, COUNT(scanned_at) AS inside
           FROM shows LEFT JOIN orders ON orders.show_id = shows.id AND status = 'paid' LEFT JOIN tickets ON order_id = orders.id AND free = 0
           WHERE starts_at > ? GROUP BY shows.id ORDER BY starts_at""",
        (stamp(request.now - timedelta(days=14)),),
    ).fetchall()
    lines = [part("<tr><td>$when</td><td><a href='/box-office/shows/$id'>$title</a></td><td>$sold of 112</td><td>$takings</td><td>$state</td></tr>", id=row["id"],
                  when=when(row["starts_at"]), title=row["title"], sold=row["sold"], takings=euros(row["takings"]),
                  state="cancelled" if row["cancelled_at"] else f"{row['inside']} came" if row["inside"] else "") for row in rows]
    return page(request.config, "Box office", render("box-office.html", rows=lines))


@route("GET", "/box-office/shows/<id>")
def show_sales(request, id):
    require_login(request)
    show, found = shows.get(request.conn, id), orders.of_show(request.conn, id)
    button = "<form method='post' action='/box-office/orders/$id/refund'><button class='quiet'>Refund</button></form>"
    rows = [part("<tr><td>$name</td><td>$email</td><td>$seats</td><td>$total</td><td>$state</td><td>$button</td></tr>", name=row["name"] or "Counter", email=row["email"],
                 seats=row["seats"], total=euros(row["total"]), state=f"{row['inside']} inside" if row["inside"] else row["status"],
                 button=part(button, id=row["id"]) if row["status"] == "paid" and not row["inside"] and show["starts_at"] > stamp(request.now) else "") for row in found]
    best = plan.best_together(2, shows.taken(request.conn, id))
    body = render("sales.html", id=id, title=show["title"], when=when(show["starts_at"]), rows=rows, best=" ".join(best or []),
                  state=f"Cancelled on {show['cancelled_at']}" if show["cancelled_at"] else "")
    return page(request.config, show["title"], body)


@route("POST", "/box-office/shows/<id>/sell")
def sell(request, id):
    """Sell seats at the counter. They were paid in cash or by card before this button is pressed."""
    require_login(request)
    order = orders.hold(request.conn, id, request.form.get("seats", "").upper().split(), request.now, sold_by="counter")
    orders.paid(request.conn, order["id"], "counter", request.now)
    return redirect(f"/orders/{order['id']}?key={order['key']}")


def give_back(request, order):
    note = payments.refund(request.config, order)
    mail.send(request.config, mail.refund_email(request.config, order, shows.get(request.conn, order["show_id"])))
    return note


@route("POST", "/box-office/orders/<id>/refund")
def refund(request, id):
    require_login(request)
    order = orders.refund(request.conn, id)
    note = give_back(request, order)
    return page(request.config, "Refunded", part("<h1>Refunded $total</h1><p>$note</p><p><a href='/box-office/shows/$show'>Back</a></p>", total=euros(order["total"]),
                                                note=note, show=order["show_id"]))


@route("POST", "/box-office/shows/<id>/cancel")
def cancel(request, id):
    require_login(request)
    for order in orders.cancel_show(request.conn, id, request.now):
        give_back(request, order)
    return redirect(f"/box-office/shows/{id}")


@route("GET", "/door/<id>")
def door(request, id):
    require_login(request)
    show = shows.get(request.conn, id)
    return page(request.config, "Door", render("door.html", id=id, title=show["title"], when=when(show["starts_at"])), "door.js")


@route("POST", "/api/door/<id>")
def scan(request, id):
    require_login(request)
    welcome, text = orders.scan(request.conn, id, str(request.json.get("code", "")), request.now)
    return as_json({"welcome": welcome, "text": text})
