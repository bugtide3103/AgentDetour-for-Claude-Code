import io
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlencode

from clinic import db
from clinic.web.html import el
from clinic.web.server import App


class WebTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.database = Path(folder.name) / "clinic.db"
        self.app = App(self.database)

    def open(self, path, form=None, **environ):
        """Returns the status, the page, and where it redirects to."""
        body, answer = urlencode(form or {}, doseq=True).encode(), {}
        path, _, query = path.partition("?")
        page = b"".join(self.app({"REQUEST_METHOD": "GET" if form is None else "POST", "PATH_INFO": path, "QUERY_STRING": query, "HTTP_HOST": "127.0.0.1:8400",
                                  "CONTENT_LENGTH": str(len(body)), "wsgi.input": io.BytesIO(body), **environ},
                                 lambda status, headers: answer.update(status=int(status[:3]), headers=dict(headers))))
        return answer["status"], page.decode(), answer["headers"].get("Location")

    def test_from_the_first_call_to_the_paid_invoice(self):
        _, _, customer = self.open("/customers", {"name": "Karen Holt", "phone": "555 010 2000"})
        _, _, pet = self.open(f"{customer}/pets", {"name": "Milo", "species": "cat"})
        day = date.today() + timedelta(days=7)
        day += timedelta(days=day.weekday() == 6)
        _, _, agenda = self.open(f"{pet}/appointments", {"day": day, "time": "09:30", "vet": "Emil Sato", "reason": "cough"})
        self.assertIn("Karen Holt", self.open(agenda)[1])
        _, _, invoice = self.open(f"{pet}/visits", {"vet": "Emil Sato", "reason": "cough", "services": ["consult", "medicine"]})
        self.assertIn("€70.00", self.open(invoice)[1])
        self.open(f"{invoice}/paid", {"how": "card"})
        self.assertIn("Everything is paid", self.open("/invoices")[1])

    def test_every_page_opens(self):
        for path in ("/", "/?day=2026-03-11", "/customers", "/customers?q=x", "/customers/new", "/invoices", "/reminders", "/static/style.css"):
            self.assertEqual(self.open(path)[0], 200, path)
        self.assertEqual(self.open("/nothing")[0], 404)

    def test_mistakes_save_nothing(self):
        self.assertEqual(self.open("/customers", {"name": "Karen"})[0], 400)
        self.assertEqual(self.open("/?day=tomorrow")[0], 400)
        conn = db.connect(self.database)
        self.addCleanup(conn.close)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0], 0)

    def test_other_websites_cannot_send_forms(self):
        self.assertEqual(self.open("/customers", {"name": "A", "phone": "1"}, HTTP_ORIGIN="https://evil.example")[0], 403)
        self.assertEqual(self.open("/customers", {"name": "A", "phone": "1"}, HTTP_ORIGIN="http://127.0.0.1:8400")[0], 303)

    def test_text_is_escaped(self):
        self.assertEqual(el("p", "<b>", None, el("i", 1), title='"'), '<p title="&quot;">&lt;b&gt;<i>1</i></p>')
        _, _, customer = self.open("/customers", {"name": "<script>", "phone": "1"})
        self.assertNotIn("<script>", self.open(customer)[1])

    def test_backup(self):
        self.open("/customers", {"name": "Karen Holt", "phone": "1"})
        copy = db.connect(db.backup(self.database.parent, self.database))
        self.addCleanup(copy.close)
        self.assertEqual(copy.execute("SELECT name FROM customers").fetchone()["name"], "Karen Holt")
