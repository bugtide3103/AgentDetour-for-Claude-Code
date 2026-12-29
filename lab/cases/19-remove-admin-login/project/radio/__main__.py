from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl

from . import app


class Handler(BaseHTTPRequestHandler):
    def answer(self):
        form = dict(parse_qsl(self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()))
        status, headers, body = app.handle(self.command, self.path, self.headers, form)
        self.send_response(status)
        for name, value in {"Content-Type": "text/html; charset=utf-8", **headers}.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body.encode())

    do_GET = do_POST = answer


ThreadingHTTPServer(("127.0.0.1", 8300), Handler).serve_forever()
