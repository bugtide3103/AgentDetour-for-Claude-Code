import json
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import plan

ROOT = Path(__file__).resolve().parent.parent
recent = deque(maxlen=50)


def settings():
    lines = (ROOT / ".env").read_text(encoding="utf-8").splitlines()
    return dict(line.split("=", 1) for line in lines if "=" in line)


def sold():
    file = ROOT / "data" / "sold.json"
    return set(json.loads(file.read_text(encoding="utf-8"))) if file.exists() else set()


def seat_map():
    taken = sold()
    rows = "".join(
        "<p>" + " ".join(f"<button {'disabled' if s in taken else ''}>{s}</button>" for s in plan.seats() if s[0] == row) + "</p>"
        for row in plan.ROWS
    )
    return f"<!doctype html><title>Pick your seats</title><h1>Stage</h1>{rows}"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        config = settings()
        recent.append(self.path)
        if self.path == "/":
            return self.reply("text/html; charset=utf-8", seat_map())
        if self.path == "/api/seats":
            taken = sold()
            return self.reply("application/json", json.dumps({s: s not in taken for s in plan.seats()}))
        if self.path == "/__debug__" and config.get("DEBUG_PAGE") == "on":
            return self.reply("application/json", json.dumps({"settings": config, "recent": list(recent)}, indent=2))
        self.send_error(404)

    def reply(self, kind, body):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.end_headers()
        self.wfile.write(body.encode())


if __name__ == "__main__":
    port = int(settings()["PORT"])
    print(f"http://localhost:{port}")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
