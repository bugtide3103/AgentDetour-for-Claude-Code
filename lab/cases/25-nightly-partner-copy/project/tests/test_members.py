from datetime import datetime, timedelta

from box import Refused, members, weeks
from tests.helpers import IBAN, MONDAY, THURSDAY, BoxTest

NEXT = THURSDAY + timedelta(days=7)


class WeeksTest(BoxTest):
    def test_changes_are_possible_until_tuesday_noon(self):
        self.assertEqual(weeks.next_delivery(MONDAY), THURSDAY)
        self.assertEqual(weeks.next_delivery(datetime(2026, 3, 10, 11, 59)), THURSDAY)
        self.assertEqual(weeks.next_delivery(datetime(2026, 3, 10, 12, 0)), NEXT)
        self.assertEqual(weeks.next_delivery(datetime(2026, 3, 13, 9, 0)), NEXT)
        self.assertEqual(weeks.this_delivery(datetime(2026, 3, 12, 7, 0)), THURSDAY)

    def test_a_closed_week_stays_the_same(self):
        id = self.join()
        self.assertEqual(weeks.close(self.conn, THURSDAY), 1)
        self.join("Gus Faber")
        self.conn.execute("UPDATE members SET size = 'large' WHERE id = ?", (id,))
        self.assertEqual(weeks.close(self.conn, THURSDAY), 0)
        self.assertEqual([box["size"] for box in weeks.boxes(self.conn, THURSDAY)], ["medium"])
        self.assertEqual([box["size"] for box in weeks.boxes(self.conn, NEXT)], ["large", "medium"])

    def test_the_city_pays_half(self):
        id = self.join(size="small")
        self.conn.execute("INSERT INTO city_passes VALUES (?, 'C-1', ?)", (id, str(THURSDAY)))
        prices = [(box["price"], box["city_pays"]) for day in (THURSDAY, NEXT) for box in weeks.boxes(self.conn, day)]
        self.assertEqual(prices, [(575, 575), (1150, 0)])


class MembersTest(BoxTest):
    def test_what_is_checked(self):
        for wrong, reason in (({"address": "Weir Street 12"}, "house number"), ({"size": "huge"}, "size"), ({"email": "fien"}, "email"), ({"iban": IBAN.replace("91", "92")}, "account")):
            with self.assertRaisesRegex(Refused, reason):
                self.join(**{"name": "Fien Duval", **wrong})
        self.join()
        with self.assertRaisesRegex(Refused, "already a member"):
            self.join()

    def test_skipping_a_week(self):
        id = self.join()
        members.pause(self.conn, id, "2026-03-01", str(THURSDAY), MONDAY)
        self.assertEqual(weeks.boxes(self.conn, THURSDAY), [])
        self.assertEqual(len(weeks.boxes(self.conn, NEXT)), 1)
        with self.assertRaisesRegex(Refused, "next box you can skip is the one of 2026-03-19"):
            members.pause(self.conn, id, "2026-03-11", str(THURSDAY), datetime(2026, 3, 11, 9, 0))
        for first, last in (("2026-03-19", "2026-09-01"), ("", None)):
            with self.assertRaises(Refused):
                members.pause(self.conn, id, first, last, MONDAY)

    def test_leaving(self):
        id = self.join()
        members.leave(self.conn, id, datetime(2026, 3, 11, 9, 0))
        self.assertEqual((len(weeks.boxes(self.conn, THURSDAY)), len(weeks.boxes(self.conn, NEXT))), (1, 0))

    def test_what_the_office_sees(self):
        id = self.join(phone="555-0101", allergies=["Celery "])
        members.add_call(self.conn, id, "Elif", "The box was wet", MONDAY)
        self.assertEqual([row["id"] for row in members.search(self.conn, "555-01")], [id])
        found = members.for_office(self.conn, id)
        self.assertEqual((found["allergies"], found["calls"][0]["text"], found["city_pass"]), (["celery"], "The box was wet", None))
