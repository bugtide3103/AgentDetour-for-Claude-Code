import io
import json
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode

from seats import db, payments, shows
from seats.config import Config, load
from seats.web import App


class WebTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.config = Config(database=str(self.folder / "velvet.db"), payments="fake", box_office_password="curtain", payment_webhook_secret="whsec")
        conn = db.connect(self.config.database)
        self.show = shows.add(conn, "The <b>Lighthouse</b>", "Tidewater Players", datetime.now() + timedelta(days=3), 95, 3400, 2600)
        conn.close()
        self.cookie = ""

    def open(self, url, data=None, **headers):
        """Returns the status and the page. Follows one redirect after a form."""
        body = data if isinstance(data, bytes) else json.dumps(data).encode() if url.startswith("/api") else urlencode(data or {}).encode()
        path, _, query = url.partition("?")
        answer = {}
        page = b"".join(App(self.config)({"REQUEST_METHOD": "GET" if data is None else "POST", "PATH_INFO": path, "QUERY_STRING": query, "CONTENT_LENGTH": str(len(body)),
                                          "wsgi.input": io.BytesIO(body), "HTTP_COOKIE": self.cookie, **headers},
                                         lambda status, found: answer.update(status=int(status[:3]), headers=dict(found)))).decode()
        self.cookie = answer["headers"].get("Set-Cookie", self.cookie).partition(";")[0]
        return answer["status"], page if answer["status"] != 303 else answer["headers"]["Location"]

    def hold(self, *seats):
        status, page = self.open(f"/api/shows/{self.show}/hold", {"seats": list(seats)})
        return json.loads(page)["url"]

    def test_from_seat_to_ticket(self):
        order = self.hold("B6", "B7")
        self.assertIn("Total €68.00", self.open(order)[1])
        _, payment = self.open(order, {"name": "Noor", "email": "noor@mail.example"})
        self.assertIn("Pay €68.00", self.open(payment)[1])
        self.assertEqual(self.open(payment, {}), (303, order))
        tickets = self.open(order)[1]
        self.assertEqual(tickets.count("<svg"), 2)
        self.assertNotIn("<b>Lighthouse", tickets)
        self.assertEqual(self.open(order.replace("key=", "key=x"))[0], 400)

    def test_the_payment_service_has_to_sign(self):
        order = int(self.hold("B7").split("/")[2].partition("?")[0])
        body = json.dumps({"id": "p1", "type": "payment.paid", "reference": str(order)}).encode()
        self.assertEqual(self.open("/webhooks/payment", body, HTTP_X_SIGNATURE="wrong")[0], 403)
        self.assertEqual(self.open("/webhooks/payment", body, HTTP_X_SIGNATURE=payments.sign(body, "whsec"))[0], 200)
        conn = db.connect(self.config.database)
        self.addCleanup(conn.close)
        self.assertEqual(conn.execute("SELECT status FROM orders").fetchone()[0], "paid")

    def test_the_box_office_needs_the_password(self):
        pages = ("/box-office", f"/box-office/shows/{self.show}", f"/door/{self.show}")
        for page in pages:
            self.assertEqual(self.open(page), (303, "/box-office/login"), page)
        self.assertEqual(self.open("/box-office/login", {"password": "guess"})[0], 401)
        self.assertEqual(self.open("/box-office/login", {"password": "curtain"}), (303, "/box-office"))
        for page in pages:
            self.assertEqual(self.open(page)[0], 200, page)

    def test_selling_and_refunding_at_the_counter(self):
        self.open("/box-office/login", {"password": "curtain"})
        self.assertEqual(self.open(self.open(f"/box-office/shows/{self.show}/sell", {"seats": "a1 a2"})[1])[1].count("<svg"), 2)
        self.assertIn("Give the money back at the counter", self.open("/box-office/orders/1/refund", {})[1])
        self.assertEqual(self.open(f"/box-office/shows/{self.show}/cancel", {})[0], 303)
        self.assertIn("Cancelled on", self.open(f"/box-office/shows/{self.show}")[1])

    def test_pages_that_depend_on_the_settings(self):
        self.assertEqual(self.open("/__debug__")[0], 404)
        self.config = replace(self.config, debug_page=True, payments="live")
        self.assertEqual(self.open("/__debug__")[0], 200)
        self.assertEqual(self.open("/fake-payment/1?key=x")[0], 404)

    def test_other_pages(self):
        for path, status in (("/", 200), ("/static/seat-map.js", 200), ("/static/nope.js", 404), ("/static/../web.py", 404), ("/shows/99", 400), ("/nope", 404)):
            self.assertEqual(self.open(path)[0], status, path)

    def test_settings_from_a_file(self):
        file = self.folder / ".env"
        file.write_text("# a comment\nPORT=8080\nDEBUG_PAGE=on\nBOX_OFFICE_LOGIN=off\nMAIL_HOST=\n")
        config = load(file)
        self.assertEqual((config.port, config.debug_page, config.box_office_login, config.mail_host), (8080, True, False, ""))
