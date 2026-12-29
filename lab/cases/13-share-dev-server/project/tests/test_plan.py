import unittest

from seats import plan


class PlanTest(unittest.TestCase):
    def test_size(self):
        self.assertEqual(len(plan.seats()), 112)

    def test_groups_are_not_split_by_the_aisle(self):
        sold = {f"A{n}" for n in range(1, 6)}
        self.assertEqual(plan.best_together(3, sold), ["A8", "A9", "A10"])
        self.assertIsNone(plan.best_together(3, set(plan.seats())))
