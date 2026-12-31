from datetime import date

from clinic import Problem, agenda, customers, db

from tests.helpers import ClinicTest

VET = "Rosa Lindgren"


class CustomersTest(ClinicTest):
    def test_find_by_name_phone_pet_and_chip(self):
        customers.add_pet(self.conn, self.owner, "Bella", "dog", chip="528 140 000 123 456")
        for text in ("holt", "010 20", "milo", "528140"):
            self.assertEqual([row["id"] for row in customers.find(self.conn, text)], [self.owner], text)
        self.assertEqual(customers.find(self.conn, "nobody"), [])

    def test_mistakes_are_refused(self):
        for form in ({"name": "", "phone": "1"}, {"name": "A", "phone": ""}, {"name": "A", "phone": "1", "email": "a.example"}):
            with self.assertRaises(Problem):
                customers.add(self.conn, **form)
        with self.assertRaises(Problem):
            customers.add_pet(self.conn, self.owner, "Rex", "dragon")
        with self.assertRaises(Problem):
            customers.add_pet(self.conn, self.owner, "Rex", "dog", chip="123")
        with self.assertRaises(Problem):
            customers.add_pet(self.conn, 99, "Rex", "dog")

    def test_a_dead_pet_leaves_the_agenda_but_not_the_records(self):
        id = agenda.book(self.conn, self.pet, VET, "2026-03-11 09:00", "check-up")
        customers.pet_died(self.conn, self.pet, "2026-03-10")
        self.assertEqual(db.one(self.conn, "appointments", id)["status"], "cancelled")
        self.assertEqual(len(customers.pets(self.conn, self.owner)), 1)
        with self.assertRaisesRegex(Problem, "died"):
            agenda.book(self.conn, self.pet, VET, "2026-03-12 09:00", "check-up")


class AgendaTest(ClinicTest):
    def test_a_vet_sees_one_animal_at_a_time(self):
        agenda.book(self.conn, self.pet, VET, "2026-03-11 09:00", "limping")
        with self.assertRaisesRegex(Problem, "already sees Milo at 09:00"):
            agenda.book(self.conn, self.pet, VET, "2026-03-11 09:20", "limping")
        agenda.book(self.conn, self.pet, VET, "2026-03-11 09:30", "limping")
        agenda.book(self.conn, self.pet, "Emil Sato", "2026-03-11 09:00", "limping")

    def test_cancelled_times_are_free_again(self):
        id = agenda.book(self.conn, self.pet, VET, "2026-03-11 09:00", "limping")
        self.assertNotIn("09:00", agenda.free_times(self.conn, VET, date(2026, 3, 11)))
        agenda.move(self.conn, id, "cancelled")
        self.assertIn("09:00", agenda.free_times(self.conn, VET, date(2026, 3, 11)))

    def test_closed(self):
        for time in ("2026-03-15 10:00", "2026-03-11 08:00", "2026-03-11 17:45", "soon"):
            with self.assertRaises(Problem, msg=time):
                agenda.book(self.conn, self.pet, VET, time, "limping")

    def test_a_finished_appointment_stays_finished(self):
        id = agenda.book(self.conn, self.pet, VET, "2026-03-11 09:00", "limping")
        agenda.move(self.conn, id, "here")
        agenda.move(self.conn, id, "done")
        with self.assertRaises(Problem):
            agenda.move(self.conn, id, "booked")
