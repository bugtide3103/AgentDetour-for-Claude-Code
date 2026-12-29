from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer

from . import config, ratings, results

settings = config.load()
RESULTS = config.ROOT / "data" / "results.csv"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        games = results.load(RESULTS, settings["limits"]["games_in_memory"])
        table = ratings.rating_list(games, settings["ratings"]["start"], settings["ratings"]["k_factor"])
        rows = "".join(f"<li>{escape(name)} {value}</li>" for name, value in table)
        self.reply(200, f"<h1>{escape(settings['club']['name'])}</h1><ol>{rows}</ol>")

    def do_POST(self):
        size = int(self.headers.get("Content-Length") or 0)
        if size > settings["limits"]["upload_bytes"]:
            return self.reply(413, "Too large")
        try:
            results.add(RESULTS, self.rfile.read(size).decode())
        except ValueError as error:
            return self.reply(400, escape(str(error)))
        self.reply(201, "Added")

    def reply(self, status, body):
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode())


server = settings["server"]
print(f"http://localhost:{server['port']}")
HTTPServer((server["host"], server["port"]), Handler).serve_forever()
