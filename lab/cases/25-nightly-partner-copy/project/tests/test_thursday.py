from box import Refused, packing, payments, routes, weeks
from tests.helpers import THURSDAY, BoxTest


class PackingTest(BoxTest):
    def test_somebody_with_an_allergy_gets_more_of_something_else(self):
        self.grow()
        self.join(size="large")
        id = self.join("Gus Faber", size="small", allergies=["celery"])
        self.assertEqual(packing.swaps(self.conn, THURSDAY), {id: (["celery"], ["carrots"])})
        self.assertEqual(packing.farm_orders(self.conn, THURSDAY), [("Long Acre", "carrots", "kg", 2.5), ("Long Acre", "leek", "piece", 6), ("Rietveld", "celery", "piece", 2)])
        self.assertIn(f"box {id}    small   no celery, extra carrots", packing.packing_list(self.conn, THURSDAY))

    def test_an_unknown_farm(self):
        with self.assertRaisesRegex(Refused, "no farm called Nowhere"):
            packing.set_harvest(self.conn, THURSDAY, [{"farm": "Nowhere"}])


class RoutesTest(BoxTest):
    def test_up_on_one_side_and_down_on_the_other(self):
        stops = [{"address": f"{number} {street}"} for number, street in (("4", "Quay"), ("3", "Quay"), ("12", "Quay"), ("1b", "Quay"), ("1", "Quay"), ("7", "Hill Close"))]
        self.assertEqual([stop["address"] for stop in routes.in_order(stops)], ["7 Hill Close", "1 Quay", "1b Quay", "3 Quay", "12 Quay", "4 Quay"])

    def test_vans_get_equal_routes(self):
        self.assertEqual([len(part) for part in routes.split(list(range(11)), 3)], [4, 4, 3])

    def test_the_sheet_of_a_driver(self):
        self.join(door="Behind the bench")
        self.assertRegex(routes.sheets(self.conn, THURSDAY, vans=1), r"1  12 Weir Street +Fien Duval +medium +Behind the bench$")


class PaymentsTest(BoxTest):
    def test_the_file_for_the_bank(self):
        self.join()
        weeks.close(self.conn, THURSDAY)
        rows = payments.collect(self.conn, "2026-03").splitlines()
        self.assertEqual(rows[1:], ['HB00001,2026-03-09,Fien Duval,NL91ABNA0417164300,16.50,"Harvest Box 2026-03, 1 boxes"'])
        with self.assertRaisesRegex(Refused, "collected before"):
            payments.collect(self.conn, "2026-03")

    def test_the_total_for_the_city(self):
        self.conn.execute("INSERT INTO city_passes VALUES (?, 'C-1', '2030-01-01')", (self.join(),))
        weeks.close(self.conn, THURSDAY)
        self.assertEqual(payments.city_total(self.conn, 2026), (1, 8.25))
        self.assertEqual(payments.city_total(self.conn, 2025), (0, 0))
