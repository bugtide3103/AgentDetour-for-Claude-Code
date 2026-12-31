from datetime import timedelta

from seats import Refused, orders, shows
from tests.helpers import NOW, SeatsTest

LATER = NOW + timedelta(minutes=11)


class HoldTest(SeatsTest):
    def test_held_seats_are_taken_for_ten_minutes(self):
        orders.hold(self.conn, self.show, ["B6", "B7"], NOW)
        with self.assertRaisesRegex(Refused, "took one of these"):
            orders.hold(self.conn, self.show, ["B7"], NOW)
        self.assertEqual(orders.hold(self.conn, self.show, ["B7"], LATER)["status"], "held")

    def test_what_is_refused(self):
        for seats, reason in (([], "pick your seats"), (["Z9"], "pick your seats"), ([f"D{n}" for n in range(1, 10)], "8 tickets"), (["C2"], "leaves C1 alone")):
            with self.assertRaisesRegex(Refused, reason):
                orders.hold(self.conn, self.show, seats, NOW)
        with self.assertRaisesRegex(Refused, "any more"):
            orders.hold(self.conn, self.show, ["B7"], NOW + timedelta(days=8))

    def test_the_counter_may_leave_a_seat_alone(self):
        self.assertEqual(orders.hold(self.conn, self.show, ["C2"], NOW, sold_by="counter")["total"], 3400)

    def test_the_total(self):
        self.assertEqual(orders.hold(self.conn, self.show, ["C7", "D7", "D7"], NOW)["total"], 6000)


class PaymentTest(SeatsTest):
    def test_paying_late_works_if_the_seats_are_free(self):
        order = orders.hold(self.conn, self.show, ["B7"], NOW)
        orders.release_expired(self.conn, LATER)
        self.assertEqual(shows.taken(self.conn, self.show), set())
        self.assertEqual(orders.paid(self.conn, order["id"], "p1", LATER), "paid")
        self.assertEqual(shows.taken(self.conn, self.show), {"B7"})

    def test_paying_late_for_seats_that_are_gone(self):
        order = orders.hold(self.conn, self.show, ["B7"], NOW)
        self.buy("B7", now=LATER)
        self.assertEqual(orders.paid(self.conn, order["id"], "p1", LATER), "too late")
        self.assertEqual(orders.paid(self.conn, order["id"], "p1", LATER), "refunded")

    def test_being_told_twice(self):
        order = self.buy("B7")
        self.assertEqual(orders.paid(self.conn, order["id"], "again", LATER), "paid")
        self.assertEqual(orders.get(self.conn, order["id"])["payment_id"], order["payment_id"])

    def test_names_and_emails(self):
        order = orders.hold(self.conn, self.show, ["B7"], NOW)
        for name, email in (("", "a@b.example"), ("A", "a"), ("A", "a@b.example, c@d.example")):
            with self.assertRaises(Refused):
                orders.fill_in(self.conn, order["id"], name, email)


class DoorTest(SeatsTest):
    def scan(self, code, show=None):
        return orders.scan(self.conn, show or self.show, code, NOW)

    def test_a_ticket_works_once(self):
        [ticket] = orders.tickets(self.conn, self.buy("B7")["id"])
        self.assertEqual(self.scan(f"*{ticket['code'].lower()}*"), (True, "B7, Noor Visser"))
        self.assertEqual(self.scan(ticket["code"]), (False, "Already used at 14:00"))

    def test_wrong_tickets(self):
        other = shows.add(self.conn, "Matinee", "Tidewater Players", NOW + timedelta(days=1), 60, 2000, 1500)
        order = self.buy("B7")
        [ticket] = orders.tickets(self.conn, order["id"])
        self.assertRegex(self.scan(ticket["code"], other)[1], "for The Lighthouse on 2026-03-17 20:00")
        self.assertRegex(self.scan("NOPE")[1], "not one of our tickets")
        orders.refund(self.conn, order["id"])
        self.assertRegex(self.scan(ticket["code"])[1], "was refunded")

    def test_refunds(self):
        order = self.buy("B6", "B7")
        orders.refund(self.conn, order["id"])
        self.assertEqual(shows.taken(self.conn, self.show), set())
        with self.assertRaises(Refused):
            orders.refund(self.conn, order["id"])
        used = self.buy("B7")
        self.scan(orders.tickets(self.conn, used["id"])[0]["code"])
        with self.assertRaisesRegex(Refused, "already came in"):
            orders.refund(self.conn, used["id"])

    def test_cancelling_a_show(self):
        first, second = self.buy("B7"), self.buy("D7")
        self.assertEqual({order["id"] for order in orders.cancel_show(self.conn, self.show, NOW)}, {first["id"], second["id"]})
        self.assertEqual(shows.report(self.conn, "2026-03"), [])
