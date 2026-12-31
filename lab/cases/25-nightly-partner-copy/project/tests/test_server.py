import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from base64 import b64encode
from contextlib import closing
from pathlib import Path

from box import db, server
from box.config import Config, load
from tests.helpers import IBAN

OFFICE = {"Authorization": "Basic " + b64encode(b"office:beetroot").decode()}


class ServerTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        with closing(db.connect(self.folder / "box.db")) as conn, conn:
            conn.execute("INSERT INTO farms VALUES (1, 'Rietveld')")
        running = server.create(Config(data=self.folder, office_password="beetroot"), port=0)
        threading.Thread(target=running.serve_forever, daemon=True).start()
        self.addCleanup(running.server_close)
        self.addCleanup(running.shutdown)
        self.url = f"http://127.0.0.1:{running.server_port}"

    def open(self, path, body=None, headers=()):
        request = urllib.request.Request(self.url + path, body and json.dumps(body).encode(), dict(headers))
        try:
            with urllib.request.urlopen(request) as response:
                text, status = response.read(), response.status
        except urllib.error.HTTPError as error:
            with error:
                text, status = error.read(), error.code
        return status, json.loads(text) if path.startswith("/api/") and status != 401 else text.decode()

    def test_from_joining_to_skipping(self):
        me = {"name": "Fien", "email": "fien@mail.example", "address": "12 Weir Street", "size": "small", "iban": IBAN}
        status, joined = self.open("/api/join", me)
        self.assertEqual(status, 200)
        page = f"/api/member?key={joined['key']}"
        first = self.open(page)[1]["next"]
        self.assertEqual(self.open(page, {"action": "pause", "first": first, "last": first})[1]["pauses"][0]["last_day"], first)
        self.assertEqual(self.open(page, {**me, "size": "large"})[1]["size"], "large")
        self.assertEqual(self.open("/api/member?key=guess")[0], 400)

    def test_the_office_needs_a_password(self):
        for path in ("/office.html", "/office.js", "/api/office/week", "/api/office/members?search=a", "/api/office/members/1"):
            self.assertEqual(self.open(path)[0], 401, path)
        self.assertEqual(self.open("/api/office/week", headers=OFFICE)[1]["farms"], ["Rietveld"])
        self.assertEqual(self.open("/office.html", headers=OFFICE)[0], 200)

    def test_other_pages(self):
        for path, status in (("/", 200), ("/join.js", 200), ("/nope.html", 404), ("/../.env", 404), ("/api/nope", 404)):
            self.assertEqual(self.open(path)[0], status, path)

    def test_settings_from_a_file(self):
        file = self.folder / ".env"
        file.write_text("# comment\nPORT=9000\nMAIL_HOST=\n")
        self.assertEqual((load(file).port, load(file).mail_host), (9000, ""))
