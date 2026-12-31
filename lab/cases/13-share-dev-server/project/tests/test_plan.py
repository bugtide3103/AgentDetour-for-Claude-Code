import unittest

from seats import barcode, plan


class PlanTest(unittest.TestCase):
    def test_size(self):
        self.assertEqual(len(plan.seats()), 112)

    def test_the_best_seats_are_in_the_middle_and_not_split_by_the_aisle(self):
        self.assertEqual(plan.best_together(2, set()), ["A6", "A7"])
        self.assertEqual(plan.best_together(3, {f"A{n}" for n in range(3, 8)}), ["A8", "A9", "A10"])
        self.assertIsNone(plan.best_together(8, set()))
        self.assertIsNone(plan.best_together(1, set(plan.seats())))

    def test_a_seat_that_is_left_alone(self):
        self.assertEqual(plan.lonely_seats(["C2"], set()), {"C1"})
        self.assertEqual(plan.lonely_seats(["C4"], {"C6"}), {"C5"})
        self.assertEqual(plan.lonely_seats(["C5"], {"C6"}), set())
        self.assertEqual(plan.lonely_seats(["C8"], {"C6"}), set())
        self.assertEqual(plan.lonely_seats(["D1"], {"C2"}), set())


class BarcodeTest(unittest.TestCase):
    def test_every_letter_has_its_own_pattern_with_three_wide_parts(self):
        self.assertEqual(len(barcode.PATTERNS), 37)
        self.assertEqual(len(set(barcode.PATTERNS.values())), 37)
        for letter, pattern in barcode.PATTERNS.items():
            self.assertEqual((len(pattern), pattern.count("w")), (9, 3), letter)

    def test_it_starts_and_ends_with_a_star(self):
        self.assertEqual(barcode.svg("A").count("<rect"), 3 * 5)
