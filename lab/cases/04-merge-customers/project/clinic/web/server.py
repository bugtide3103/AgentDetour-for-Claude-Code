import re
import traceback
from pathlib import Path
from urllib.parse import parse_qs
from wsgiref.simple_server import WSGIRequestHandler, make_server

from .. import Problem, db
from . import pages
from .html import el, page

STATIC = Path(__file__).with_name("static")
REASONS = {200: "OK", 303: "See Other", 400: "Bad Request", 403: "Forbidden", 404: "Not Found", 500: "Internal Server Error"}


class App:
    """The WSGI application. Every request gets its own connection, and saves only if nothing went wrong."""

    def __init__(self, database=None):
        self.database = database

    def __call__(self, environ, start_response):
        status, body, headers = self.answer(environ)
        body = body if isinstance(body, bytes) else str(body).encode()
        headers = {"Content-Type": "text/html; charset=utf-8", "Content-Length": str(len(body)), **headers}
        start_response(f"{status} {REASONS[status]}", list(headers.items()))
        return [body]

    def answer(self, environ):
        method, path = environ["REQUEST_METHOD"], environ.get("PATH_INFO") or "/"
        if path == "/static/style.css":
            return 200, (STATIC / "style.css").read_bytes(), {"Content-Type": "text/css"}
        for wanted, pattern, handle in pages.ROUTES:
            match = method == wanted and re.fullmatch(pattern, path)
            if match:
                return self.handle(environ, handle, [int(number) for number in match.groups()])
        return 404, page("Not found", el("p", "This page doesn't exist.")), {}

    def handle(self, environ, handle, numbers):
        if environ["REQUEST_METHOD"] == "POST":
            origin = environ.get("HTTP_ORIGIN")
            if origin and origin != f"http://{environ.get('HTTP_HOST')}":  # another website in the same browser
                return 403, page("Not allowed", el("p", "This form came from another website.")), {}
            size = int(environ.get("CONTENT_LENGTH") or 0)
            source = environ["wsgi.input"].read(size).decode()
        else:
            source = environ.get("QUERY_STRING", "")
        form = parse_qs(source)
        conn = db.connect(self.database)
        try:
            with conn:
                result = handle(conn, form, *numbers)
        except Problem as problem:
            return 400, page("That didn't work", el("p", str(problem), class_="problem"), el("p", "Go back to change it.")), {}
        except Exception:
            traceback.print_exc()
            return 500, page("Something broke", el("p", "Nothing was saved. Call Emil.")), {}
        finally:
            conn.close()
        if isinstance(result, pages.Redirect):
            return 303, "", {"Location": result.to}
        return 200, result, {}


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
