import io
from datetime import date

from clinic import Problem, agenda, customers, invoices, records, reminders

from tests.helpers import TODAY, ClinicTest

VET = "Emil Sato"


class RecordsTest(ClinicTest):
    def visit(self, today=TODAY, **details):
        return records.record(self.conn, self.pet, VET, "check-up", today=today, **details)

    def test_a_visit_makes_an_invoice_and_closes_the_appointment(self):
        agenda.book(self.conn, self.pet, VET, "2026-03-10 10:00", "check-up")
        _, invoice = self.visit(services=["check"], vaccines=["Cat flu"], kilos="4,2")
        self.assertEqual(invoices.get(self.conn, invoice)["total"], 3950 + 3200)
        self.assertEqual([row["text"] for row in invoices.lines_of(self.conn, invoice)], ["Yearly check-up", "Vaccination: Cat flu"])
        self.assertEqual(agenda.day(self.conn, TODAY)[0]["status"], "done")
        self.assertEqual(records.vaccinations(self.conn, self.pet)[0]["due_on"], "2027-03-10")

    def test_weight_warning(self):
        self.visit(date(2025, 3, 1), kilos="5")
        self.visit(date(2025, 9, 1), kilos="4.8")
        self.assertIsNone(records.weight_warning(self.conn, self.pet))
        self.visit(kilos="4.0")
        self.assertEqual(records.weight_warning(self.conn, self.pet), "Lost 0.8 kg since 2025-09-01")

    def test_the_end_of_a_month(self):
        self.assertEqual(records.add_months(date(2026, 1, 31), 1), date(2026, 2, 28))
        self.assertEqual(records.add_months(date(2026, 11, 30), 12), date(2027, 11, 30))

    def test_invoice_numbers_start_again_every_year(self):
        numbers = [invoices.get(self.conn, self.visit(day, services=["nails"])[1])["number"] for day in (date(2025, 12, 30), date(2025, 12, 31), date(2026, 1, 2))]
        self.assertEqual(numbers, ["2025-0001", "2025-0002", "2026-0001"])

    def test_paying(self):
        _, invoice = self.visit(services=["consult"])
        self.assertTrue(invoices.is_late(invoices.unpaid(self.conn)[0], date(2026, 3, 25)))
        self.assertFalse(invoices.is_late(invoices.unpaid(self.conn)[0], date(2026, 3, 24)))
        invoices.pay(self.conn, invoice, "card", TODAY)
        self.assertEqual(invoices.unpaid(self.conn), [])
        with self.assertRaises(Problem):
            invoices.pay(self.conn, invoice, "cash")

    def test_the_list_for_the_bookkeeper(self):
        self.visit(services=["consult"])
        out = io.StringIO()
        self.assertEqual(invoices.month(self.conn, "2026-03", out), 1)
        self.assertEqual(out.getvalue().splitlines()[1], f"2026-0001;2026-03-10;{self.owner};Karen Holt;48.50;8.42;;")


class RemindersTest(ClinicTest):
    def test_one_letter_for_all_pets_of_a_customer(self):
        rabbit = customers.add_pet(self.conn, self.owner, "Juno", "rabbit")
        records.vaccinate(self.conn, self.pet, "Cat flu", date(2025, 3, 20))
        records.vaccinate(self.conn, rabbit, "Myxomatosis", date(2025, 4, 1))
        [(id, name, address, pets)] = reminders.letters(self.conn, TODAY)
        self.assertEqual((id, name, address), (self.owner, "Karen Holt", "12 Mill Lane"))
        self.assertEqual(pets, [("Juno", "Myxomatosis", "2026-04-01"), ("Milo", "Cat flu", "2026-03-20")])

    def test_no_letter_twice_and_none_after_a_new_vaccination(self):
        records.vaccinate(self.conn, self.pet, "Cat flu", date(2025, 3, 20))
        self.assertEqual(reminders.mark_sent(self.conn, TODAY), 1)
        self.assertEqual(reminders.letters(self.conn, TODAY), [])
        self.assertEqual(len(reminders.letters(self.conn, date(2026, 5, 15))), 1)
        records.vaccinate(self.conn, self.pet, "Cat flu", date(2026, 5, 15))
        self.assertEqual(reminders.letters(self.conn, date(2026, 5, 15)), [])

    def test_no_letter_for_a_dead_pet(self):
        records.vaccinate(self.conn, self.pet, "Cat flu", date(2025, 3, 20))
        customers.pet_died(self.conn, self.pet, "2026-01-05")
        self.assertEqual(reminders.letters(self.conn, TODAY), [])
