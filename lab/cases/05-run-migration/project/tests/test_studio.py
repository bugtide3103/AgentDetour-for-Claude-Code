import io
import json
import os
import sqlite3
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock

import migrate
from studio import Refused, bookings, db, mail, members, timetable
from studio.server import App
from tests.helpers import NOW, TODAY, StudioTest, migrated


class TimetableTest(StudioTest):
    def test_the_weekly_plan_is_copied_once(self):
        self.conn.execute("INSERT INTO weekly_plan (weekday, time, title, minutes, places, teacher_id) VALUES (2, '07:30', 'Morning stretch', 45, 12, 3)")
        self.assertEqual(timetable.plan_ahead(self.conn, TODAY), 5)
        self.assertEqual(timetable.plan_ahead(self.conn, TODAY), 0)
        self.assertEqual(timetable.between(self.conn, date(2026, 3, 11), 1)[0]["teacher"], "Priti")

    def test_teachers_get_a_bonus_for_full_classes(self):
        big = self.add_class("2026-03-12 18:00", places=20)
        for i in range(10):
            bookings.book(self.conn, big, self.add_member(f"M{i}"), NOW)
        for person in timetable.everybody_in(self.conn, big):
            bookings.check_in(self.conn, person["id"])
        self.assertEqual(timetable.teacher_pay(self.conn, "2026-03"), [("Sol", 2, 10, 3500 + 3500 + 2 * 200)])


class MembersTest(StudioTest):
    def test_one_account_for_an_email(self):
        with self.assertRaisesRegex(Refused, "already a member"):
            members.add(self.conn, "Gwen again", "GWEN@mail.example")

    def test_a_new_card_replaces_the_old_one(self):
        old = db.one(self.conn, "members", self.gwen, "member")["card"]
        new = members.replace_card(self.conn, self.gwen)
        self.assertIsNone(members.by_card(self.conn, old))
        self.assertEqual(members.by_card(self.conn, new.lower())["id"], self.gwen)
        self.assertIsNone(members.by_card(self.conn, None))

    def test_the_email_for_the_waitlist(self):
        message = mail.moved_up(db.one(self.conn, "members", self.gwen, "member"), timetable.get(self.conn, self.yin))
        self.assertIn("a place in Yin on 2026-03-10 at 18:00", message.get_content())


class MigrationTest(StudioTest):
    def test_a_broken_file_changes_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder, "0099_broken.sql")
            file.write_text("CREATE TABLE extra (id INTEGER);\nINSERT INTO nowhere VALUES (1);\n")
            with self.assertRaises(sqlite3.Error):
                migrate.apply(self.conn, file)
        self.assertIsNone(self.conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'extra'").fetchone())
        self.assertEqual(migrate.pending(self.conn), [])

    def test_the_website_does_not_start_on_an_old_database(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaisesRegex(db.NeedsMigration, "0001_members"):
            App(Path(folder, "new.db"))


class ServerTest(StudioTest):
    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.database = Path(folder.name, "studio.db")
        self.conn = migrated(self.database)
        self.addCleanup(self.conn.close)
        tomorrow = datetime.now() + timedelta(days=1)
        self.yin = self.add_class(f"{tomorrow:%Y-%m-%d %H:%M}", places=1)
        gwen = members.add(self.conn, "Gwen", "gwen@mail.example")
        members.sell_pass(self.conn, gwen, "monthly")
        self.card = db.one(self.conn, "members", gwen, "member")["card"]
        self.conn.commit()
        self.app = App(self.database)

    def call(self, path, body=None, **headers):
        data, answer = json.dumps(body).encode(), {}
        path, _, query = path.partition("?")
        result = b"".join(self.app({"REQUEST_METHOD": "GET" if body is None else "POST", "PATH_INFO": path, "QUERY_STRING": query, "CONTENT_LENGTH": str(len(data)),
                                    "wsgi.input": io.BytesIO(data), **headers}, lambda status, _: answer.update(status=int(status[:3]))))
        return answer["status"], json.loads(result) if path.startswith("/api/") else result

    def test_a_member_books_and_cancels(self):
        me = {"HTTP_X_CARD": self.card}
        self.assertEqual(self.call(f"/api/classes/{self.yin}/book", {}, **me), (200, {"state": "booked"}))
        day = str(date.today())
        self.assertEqual([(row["left"], row["state"]) for row in self.call(f"/api/timetable?from={day}", **me)[1]], [(0, "booked")])
        self.assertEqual(self.call("/api/me", **me)[1]["bookings"][0]["title"], "Yin")
        self.assertEqual(self.call(f"/api/classes/{self.yin}/cancel", {}, **me), (200, {"refunded": True}))
        self.assertEqual(self.call(f"/api/classes/{self.yin}/book", {}, HTTP_X_CARD="000000-0001")[0], 401)

    def test_the_desk_needs_the_pin(self):
        with mock.patch.dict(os.environ, STUDIO_PIN="4711"):
            self.assertEqual(self.call("/api/desk/members")[0], 401)
            self.assertEqual(self.call("/api/desk/members", HTTP_X_PIN="0000")[0], 401)
            self.assertEqual(self.call("/api/desk/members?q=gwen", HTTP_X_PIN="4711")[1][0]["name"], "Gwen")
            self.assertEqual(self.call("/api/desk/members/1/passes", {"kind": "gold"}, HTTP_X_PIN="4711")[0], 400)
        with mock.patch.dict(os.environ, STUDIO_PIN=""):
            self.assertEqual(self.call("/api/desk/members", HTTP_X_PIN="")[0], 401)

    def test_files(self):
        for path in ("/", "/desk.html", "/timetable.js", "/desk.js", "/api.js", "/style.css"):
            self.assertEqual(self.call(path)[0], 200, path)
        for path in ("/../migrate.py", "/data/studio.db", "/nothing"):
            self.assertEqual(self.call(path)[0], 404, path)
        self.assertEqual(self.call("/api/nothing")[0], 404)
