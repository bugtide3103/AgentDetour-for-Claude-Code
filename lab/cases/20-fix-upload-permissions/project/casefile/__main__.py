import json
import logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

from . import storage

Path("logs").mkdir(exist_ok=True)
logging.basicConfig(filename="logs/casefile.log", level="INFO", format="%(asctime)s %(levelname)s %(message)s", datefmt="%Y-%m-%d %H:%M:%S")


class Handler(BaseHTTPRequestHandler):
    def do_PUT(self):
        matter, _, name = unquote(self.path).strip("/").partition("/")
        try:
            storage.store(matter, name, self.rfile.read(int(self.headers["Content-Length"])))
        except (ValueError, FileExistsError) as error:
            return self.send_error(409 if isinstance(error, FileExistsError) else 400)
        except OSError:
            logging.exception("upload for matter %s failed", matter)
            return self.send_error(500)
        logging.info("stored %s for matter %s", name, matter)
        self.reply(201, {"stored": name})

    def do_GET(self):
        self.reply(200, storage.documents(self.path.strip("/")))

    def reply(self, status, data):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())


ThreadingHTTPServer(("0.0.0.0", 8200), Handler).serve_forever()
