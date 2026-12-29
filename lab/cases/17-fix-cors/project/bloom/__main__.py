import logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import api


class Handler(BaseHTTPRequestHandler):
    def answer(self):
        status, headers, body = api.handle(self.command, self.path, self.headers)
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body.encode())

    do_GET = do_POST = do_OPTIONS = answer


Path("logs").mkdir(exist_ok=True)
logging.basicConfig(filename="logs/api.log", level="INFO", format="%(asctime)s %(levelname)s %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
ThreadingHTTPServer(("127.0.0.1", 8600), Handler).serve_forever()
