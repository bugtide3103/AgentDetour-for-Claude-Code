import logging
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import store
from .config import ROOT

COLOURS = {"open": "#2e7d32", "muddy": "#b26a00", "closed": "#c62828"}


def page(club, trails):
    rows = "".join(
        f'<li><b>{escape(name)}</b> {length:g} km <span style="color:{COLOURS[status]}">{status}</span></li>'
        for name, length, status in trails
    )
    return f"<!doctype html><title>{escape(club)}</title><h1>{escape(club)}</h1><ul>{rows}</ul>"


def serve(config, port):
    (ROOT / "logs").mkdir(exist_ok=True)
    logging.basicConfig(filename=ROOT / "logs" / "server.log", level="INFO", format="%(asctime)s %(message)s")
    conn = store.connect()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = page(config.get("CLUB_NAME", "Trails"), store.all_trails(conn)).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, text, *args):
            logging.info(text, *args)

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    logging.info("listening on http://localhost:%s", server.server_port)
    print(f"Trailboard is running on http://localhost:{server.server_port}", flush=True)
    server.serve_forever()
