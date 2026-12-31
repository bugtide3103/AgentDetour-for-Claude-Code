import hmac
import json
import re
import traceback
from base64 import b64decode
from contextlib import closing
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import Refused, db, mail, members, packing, weeks

PUBLIC = Path(__file__).resolve().parent.parent / "public"
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css"}
OFFICE_PAGES = {"/office.html", "/office.js"}


def this_week(conn, now):
    day = weeks.next_delivery(now)
    return {"day": str(day), "prices": weeks.PRICES, "vegetables": [{"name": row["vegetable"], "farm": row["farm"]} for row in packing.harvest(conn, day)]}


def join(config, conn, data, now):
    result = members.join(conn, data, now)
    mail.send(config, [mail.welcome(config, members.by_key(conn, result["key"]))])
    return result


def member_page(conn, key, now):
    member = members.by_key(conn, key)
    return {**members.details(conn, member), "next": str(weeks.next_delivery(now))}


def change_member(conn, key, data, now):
    id = members.by_key(conn, key)["id"]
    if data.get("action") == "pause":
        members.pause(conn, id, data.get("first"), data.get("last"), now)
    elif data.get("action") == "leave":
        members.leave(conn, id, now)
    else:
        members.change(conn, id, data)
    return member_page(conn, key, now)


def office_week(conn, now):
    day = weeks.this_delivery(now)
    count = {size: 0 for size in packing.SIZES}
    for box in weeks.boxes(conn, day):
        count[box["size"]] += 1
    return {"day": str(day), "count": count, "different": len(packing.swaps(conn, day)), "next": str(weeks.next_delivery(now)),
            "farms": [row["name"] for row in conn.execute("SELECT name FROM farms ORDER BY name")],
            "harvest": [dict(row) for row in packing.harvest(conn, weeks.next_delivery(now))]}


class Handler(BaseHTTPRequestHandler):
    config = None

    def route(self, method, path, query):
        """The answer for an address, or None if there is no such thing."""
        now, config = datetime.now(), self.config
        with closing(db.connect(config.data / "box.db")) as conn, conn:
            match (method, path):
                case "GET", "/api/week":
                    return this_week(conn, now)
                case "POST", "/api/join":
                    return join(config, conn, self.body(), now)
                case "GET", "/api/member":
                    return member_page(conn, query.get("key"), now)
                case "POST", "/api/member":
                    return change_member(conn, query.get("key"), self.body(), now)
                case "GET", "/api/office/week":
                    return office_week(conn, now)
                case "POST", "/api/office/harvest":
                    data = self.body()
                    packing.set_harvest(conn, date.fromisoformat(data["day"]), data["rows"])
                    return office_week(conn, now)
                case "GET", "/api/office/members":
                    return [{name: row[name] for name in ("id", "name", "address", "size", "ends_on")} for row in members.search(conn, query.get("search", ""))]
            if found := re.fullmatch(r"/api/office/members/(\d+)(/calls)?", path):
                id = int(found[1])
                if method == "POST" and found[2]:
                    data = self.body()
                    members.add_call(conn, id, str(data.get("who", "")), str(data.get("text", "")), now)
                if method == "GET" or found[2]:
                    return members.for_office(conn, id)
        return None

    def body(self):
        try:
            return dict(json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 100_000))))
        except (ValueError, TypeError):
            raise Refused("That is not the right format") from None

    def is_office(self):
        kind, _, value = self.headers.get("Authorization", "").partition(" ")
        try:
            given = b64decode(value).decode().partition(":")[2]
        except ValueError:
            return False
        wanted = self.config.office_password
        return kind == "Basic" and bool(wanted) and hmac.compare_digest(given.encode(), wanted.encode())

    def handle_request(self):
        url = urlsplit(self.path)
        if (url.path in OFFICE_PAGES or url.path.startswith("/api/office/")) and not self.is_office():
            return self.answer(401, "text/plain", b"Password needed", {"WWW-Authenticate": 'Basic realm="Office"'})
        if not url.path.startswith("/api/"):
            return self.file(url.path)
        try:
            result = self.route(self.command, url.path, {name: values[0] for name, values in parse_qs(url.query).items()})
            status = 404 if result is None else 200
        except Refused as refused:
            status, result = 400, {"error": str(refused)}
        except Exception:
            traceback.print_exc()
            status, result = 500, {"error": "Something went wrong"}
        return self.answer(status, "application/json", json.dumps(result).encode())

    def file(self, path):
        file = PUBLIC / ("index.html" if path == "/" else path.lstrip("/"))
        if self.command != "GET" or not re.fullmatch(r"/|/[a-z]+\.(html|js|css)", path) or not file.exists():
            return self.answer(404, "text/plain", b"Not found")
        return self.answer(200, TYPES[file.suffix], file.read_bytes())

    def answer(self, status, kind, body, headers=()):
        self.send_response(status)
        for name, value in {"Content-Type": kind, "Content-Length": str(len(body)), "Cache-Control": "no-store", **dict(headers)}.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_POST = handle_request

    def log_message(self, *args):
        pass


def create(config, port=None):
    return ThreadingHTTPServer(("127.0.0.1", config.port if port is None else port), type("BoxHandler", (Handler,), {"config": config}))


def serve(config):
    server = create(config)
    print(f"Harvest Box is on http://localhost:{config.port}, stop with Ctrl+C")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
