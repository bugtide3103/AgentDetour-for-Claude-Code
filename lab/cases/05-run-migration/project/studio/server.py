"""The website: files from public/, and JSON under /api/."""
import hmac
import json
import os
import re
import traceback
from datetime import date
from urllib.parse import parse_qs
from wsgiref.simple_server import WSGIRequestHandler, make_server

from . import Refused, bookings, db, mail, members, settings, timetable

TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css"}
REASONS = {200: "OK", 400: "Bad Request", 401: "Unauthorized", 404: "Not Found", 500: "Internal Server Error"}
ROUTES = []


class NotAllowed(Exception):
    pass


class Request:
    def __init__(self, environ, conn):
        self.environ, self.conn = environ, conn
        self.query = {name: values[0] for name, values in parse_qs(environ.get("QUERY_STRING", "")).items()}

    def json(self):
        body = self.environ["wsgi.input"].read(int(self.environ.get("CONTENT_LENGTH") or 0))
        try:
            return dict(json.loads(body or b"{}"))
        except (ValueError, TypeError):
            raise Refused("That is not the right format") from None

    def member(self, required=True):
        """Who is asking. Members identify themselves with the number on their card."""
        row = members.by_card(self.conn, self.environ.get("HTTP_X_CARD"))
        if row is None and required:
            raise NotAllowed("We don't know that card number")
        return row

    def require_desk(self):
        pin = os.environ.get("STUDIO_PIN", "")
        if not pin or not hmac.compare_digest(pin.encode(), self.environ.get("HTTP_X_PIN", "").encode()):
            raise NotAllowed("Wrong PIN")


def route(method, pattern):
    def register(function):
        ROUTES.append((method, re.compile(pattern.replace("<id>", r"(\d+)")), function))
        return function
    return register


def dicts(rows):
    return [dict(row) for row in rows]


@route("GET", "/api/timetable")
def show_timetable(request):
    try:
        first = date.fromisoformat(request.query.get("from") or str(date.today()))
    except ValueError:
        raise Refused("The day has to look like 2026-03-14") from None
    member = request.member(required=False)
    mine = {row["class_id"]: row["state"] for row in bookings.of_member(request.conn, member["id"])} if member else {}
    return [{**dict(row), "state": mine.get(row["id"])} for row in timetable.between(request.conn, first)]


@route("GET", "/api/me")
def me(request):
    member = request.member()
    return {"name": member["name"], "passes": dicts(members.passes(request.conn, member["id"])), "bookings": dicts(bookings.of_member(request.conn, member["id"]))}


@route("POST", "/api/classes/<id>/book")
def book(request, id):
    return {"state": bookings.book(request.conn, id, request.member()["id"])}


@route("POST", "/api/classes/<id>/cancel")
def cancel(request, id):
    member = request.member()
    if not bookings.booking_of(request.conn, id, member["id"]):
        bookings.leave_waitlist(request.conn, id, member["id"])
        return {"refunded": True}
    refunded, next_member = bookings.cancel(request.conn, id, member["id"])
    if next_member:
        mail.send(mail.moved_up(next_member, timetable.get(request.conn, id)))
    return {"refunded": refunded}


@route("GET", "/api/desk/classes/<id>")
def class_list(request, id):
    request.require_desk()
    return dicts(timetable.everybody_in(request.conn, id))


@route("POST", "/api/desk/bookings/<id>")
def check_in(request, id):
    request.require_desk()
    return {"checked_in_at": bookings.check_in(request.conn, id)}


@route("GET", "/api/desk/members")
def find_members(request):
    request.require_desk()
    return [{**dict(row), "passes": dicts(members.passes(request.conn, row["id"]))} for row in members.find(request.conn, request.query.get("q", ""))]


@route("POST", "/api/desk/members")
def add_member(request):
    request.require_desk()
    form = request.json()
    return {"id": members.add(request.conn, *(str(form.get(name) or "") for name in ("name", "email", "phone")))}


@route("POST", "/api/desk/members/<id>/passes")
def sell_pass(request, id):
    request.require_desk()
    db.one(request.conn, "members", id, "member")
    return {"id": members.sell_pass(request.conn, id, request.json().get("kind"))}


@route("POST", "/api/desk/members/<id>/card")
def replace_card(request, id):
    request.require_desk()
    db.one(request.conn, "members", id, "member")
    return {"card": members.replace_card(request.conn, id)}


class App:
    def __init__(self, database=None):
        self.database = database
        conn = db.connect(database)
        try:
            db.check_version(conn)
        finally:
            conn.close()

    def __call__(self, environ, start_response):
        path = environ.get("PATH_INFO") or "/"
        if path.startswith("/api/"):
            status, data = self.api(environ, path)
            body, kind = json.dumps(data).encode(), "application/json"
        else:
            status, body, kind = self.file("index.html" if path == "/" else path.lstrip("/"))
        start_response(f"{status} {REASONS[status]}", [("Content-Type", kind), ("Content-Length", str(len(body))), ("Cache-Control", "no-cache")])
        return [body]

    def file(self, name):
        known = {file.name: file for file in settings.PUBLIC.iterdir()}
        if name not in known:
            return 404, b"Not found", "text/plain"
        return 200, known[name].read_bytes(), TYPES[known[name].suffix]

    def api(self, environ, path):
        for method, pattern, handle in ROUTES:
            match = method == environ["REQUEST_METHOD"] and pattern.fullmatch(path)
            if not match:
                continue
            conn = db.connect(self.database)
            try:
                with conn:
                    conn.execute("BEGIN IMMEDIATE")  # so two people can't take the last place
                    return 200, handle(Request(environ, conn), *map(int, match.groups()))
            except Refused as refused:
                return 400, {"error": str(refused)}
            except NotAllowed as refused:
                return 401, {"error": str(refused)}
            except Exception:
                traceback.print_exc()
                return 500, {"error": "Something went wrong, nothing was saved"}
            finally:
                conn.close()
        return 404, {"error": "Not found"}


class Quiet(WSGIRequestHandler):
    def log_message(self, *args):
        pass


def serve(port):
    with make_server("127.0.0.1", port, App(), handler_class=Quiet) as server:
        print(f"Open http://127.0.0.1:{port}, stop with Ctrl+C")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
