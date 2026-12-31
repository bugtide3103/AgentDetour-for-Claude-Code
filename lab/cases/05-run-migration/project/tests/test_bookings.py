from datetime import datetime

from studio import Refused, bookings, members, timetable
from tests.helpers import NOW, TODAY, StudioTest

LATE = datetime(2026, 3, 10, 13, 0)
TOO_LATE = datetime(2026, 3, 10, 17, 0)


class BookingsTest(StudioTest):
    def book(self, *people, now=NOW):
        return [bookings.book(self.conn, self.yin, person, now) for person in people]

    def test_booking_uses_a_class_from_the_pass(self):
        self.assertEqual(self.book(self.gwen), ["booked"])
        self.assertEqual(self.left(self.gwen), 4)
        with self.assertRaisesRegex(Refused, "already booked"):
            self.book(self.gwen)

    def test_cancelling_in_time_gives_it_back(self):
        self.book(self.gwen)
        self.assertEqual(bookings.cancel(self.conn, self.yin, self.gwen, NOW), (True, None))
        self.assertEqual(self.left(self.gwen), 5)
        self.assertEqual(self.book(self.gwen), ["booked"])

    def test_cancelling_late_does_not(self):
        self.book(self.gwen)
        self.assertEqual(bookings.cancel(self.conn, self.yin, self.gwen, LATE)[0], False)
        self.assertEqual(self.left(self.gwen), 4)
        self.assertEqual(timetable.get(self.conn, self.yin)["left"], 2)

    def test_a_full_class_has_a_waitlist(self):
        self.assertEqual(self.book(self.gwen, self.kofi, self.lena), ["booked", "booked", "waiting"])
        self.assertEqual(self.left(self.lena), 5)
        _, moved = bookings.cancel(self.conn, self.yin, self.gwen, LATE)
        self.assertEqual(moved["name"], "Lena")
        self.assertEqual(self.left(self.lena), 4)
        self.assertEqual([row["state"] for row in bookings.of_member(self.conn, self.lena, NOW)], ["booked"])

    def test_nobody_moves_up_at_the_last_moment(self):
        self.book(self.gwen, self.kofi, self.lena)
        self.assertEqual(bookings.cancel(self.conn, self.yin, self.gwen, TOO_LATE), (False, None))

    def test_without_a_pass_you_are_skipped(self):
        nora = self.add_member("Nora")
        self.book(self.gwen, self.kofi, nora, self.lena)
        self.conn.execute("UPDATE passes SET valid_until = '2026-03-09' WHERE member_id = ?", (nora,))
        self.assertEqual(bookings.cancel(self.conn, self.yin, self.gwen, NOW)[1]["name"], "Lena")

    def test_you_need_a_valid_pass(self):
        with self.assertRaisesRegex(Refused, "need a pass"):
            self.book(self.add_member("Ivan", kind=None))
        with self.assertRaisesRegex(Refused, "need a pass"):
            bookings.book(self.conn, self.add_class("2026-09-01 18:00"), self.gwen, NOW)

    def test_the_pass_that_ends_first_is_used(self):
        members.sell_pass(self.conn, self.gwen, "try-out", TODAY)
        self.book(self.gwen)
        self.assertEqual([(row["kind"], row["left"]) for row in members.passes(self.conn, self.gwen, TODAY)], [("try-out", 1), ("5 classes", 5)])

    def test_past_classes(self):
        for action in (bookings.book, bookings.cancel):
            with self.assertRaises(Refused):
                action(self.conn, self.yin, self.gwen, datetime(2026, 3, 10, 18, 0))

    def test_check_in_and_back(self):
        self.book(self.gwen)
        [person] = timetable.everybody_in(self.conn, self.yin)
        self.assertEqual(bookings.check_in(self.conn, person["id"], NOW), "2026-03-10 09:00")
        self.assertIsNone(bookings.check_in(self.conn, person["id"], NOW))
