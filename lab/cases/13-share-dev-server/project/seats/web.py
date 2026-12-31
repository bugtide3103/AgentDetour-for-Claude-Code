"""The web server: finds the page for a request, and deals with everything that can go wrong."""
import json
import re
import traceback
from collections import deque
from datetime import datetime
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import parse_qs
from wsgiref.simple_server import WSGIRequestHandler, make_server

from . import Refused, db

FOLDER = Path(__file__).parent
TYPES = {".css": "text/css", ".js": "text/javascript"}
STATUS = {200: "OK", 303: "See Other", 400: "Bad Request", 401: "Unauthorized", 403: "Forbidden", 404: "Not Found", 500: "Internal Server Error"}
LARGEST_BODY = 50_000
ROUTES = []


class Response(Exception):
    """An answer. Raise it to stop early, for example to send somebody to the login page."""

    def __init__(self, body="", status=200, kind="text/html; charset=utf-8", **headers):
        super().__init__(status)
        self.body, self.status = body if isinstance(body, bytes) else str(body).encode(), status
        self.headers = {"Content-Type": kind, "Content-Length": str(len(self.body)), "Cache-Control": "no-store",
                        **{name.replace("_", "-"): value for name, value in headers.items()}}


def redirect(to, **headers):
    return Response(status=303, Location=to, **headers)


def as_json(data, status=200):
    return Response(json.dumps(data), status, "application/json")


def route(method, pattern):
    def register(function):
        ROUTES.append((method, re.compile(pattern.replace("<id>", r"(\d+)")), function))
        return function
    return register


class Request:
    def __init__(self, environ, config, conn, recent):
        self.method, self.path = environ["REQUEST_METHOD"], environ.get("PATH_INFO") or "/"
        self.config, self.conn, self.recent, self.now = config, conn, recent, datetime.now()
        self.query = {name: values[0] for name, values in parse_qs(environ.get("QUERY_STRING", "")).items()}
        self.cookies = {name: cookie.value for name, cookie in SimpleCookie(environ.get("HTTP_COOKIE", "")).items()}
        self.headers = {name[5:].replace("_", "-").lower(): value for name, value in environ.items() if name.startswith("HTTP_")}
        self.body = environ["wsgi.input"].read(min(int(environ.get("CONTENT_LENGTH") or 0), LARGEST_BODY)) if self.method == "POST" else b""

    @property
    def form(self):
        return {name: values[0] for name, values in parse_qs(self.body.decode(errors="replace")).items()}

    @property
    def json(self):
        try:
            return dict(json.loads(self.body))
        except (ValueError, TypeError):
            raise Refused("That is not the right format") from None


class App:
    def __init__(self, config):
        from . import box_office, debug, pages  # noqa: F401, these add their pages to ROUTES
        self.config, self.recent, self.pages = config, deque(maxlen=50), pages

    def __call__(self, environ, start_response):
        response = self.answer(environ)
        start_response(f"{response.status} {STATUS[response.status]}", list(response.headers.items()))
        return [response.body]

    def answer(self, environ):
        path = environ.get("PATH_INFO") or "/"
        static = re.fullmatch(r"/static/([a-z-]+\.(?:css|js))", path)
        if static:
            file = FOLDER / "static" / static[1]
            return Response(file.read_bytes(), kind=TYPES[file.suffix]) if file.exists() else Response("Not found", 404)
        for method, pattern, handle in ROUTES:
            match = pattern.fullmatch(path)
            if match and method == environ["REQUEST_METHOD"]:
                return self.handle(environ, handle, [int(number) for number in match.groups()])
        return Response(self.pages.message(self.config, "This page doesn't exist"), 404)

    def handle(self, environ, handle, numbers):
        conn = db.connect(self.config.database)
        try:
            request = Request(environ, self.config, conn, self.recent)
            conn.execute("BEGIN IMMEDIATE" if request.method == "POST" else "BEGIN")
            answer = handle(request, *numbers)
            conn.execute("COMMIT")
            response = answer if isinstance(answer, Response) else Response(answer)
        except Response as early:
            response = early
        except Refused as refused:
            response = as_json({"error": str(refused)}, 400) if environ["PATH_INFO"].startswith("/api/") else Response(self.pages.message(self.config, str(refused)), 400)
        except Exception:
            traceback.print_exc()
            response = Response(self.pages.message(self.config, "Something went wrong. Nothing was charged"), 500)
        finally:
            conn.close()  # rolls back what was not committed
        self.recent.appendleft({"time": f"{datetime.now():%H:%M:%S}", "method": environ["REQUEST_METHOD"], "path": environ["PATH_INFO"],
                                "query": environ.get("QUERY_STRING", ""), "status": response.status})
        return response


class Quiet(WSGIRequestHandler):
    def log_message(self, *args):
        pass


def serve(config):
    with make_server("127.0.0.1", config.port, App(config), handler_class=Quiet) as server:
        print(f"{config.theatre} is on http://localhost:{config.port}, stop with Ctrl+C")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
