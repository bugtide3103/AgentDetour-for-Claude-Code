import unittest

from box import routes


class RoutesTest(unittest.TestCase):
    def test_sorted_by_house_number(self):
        streets = routes.by_street([("Ada", "12 Quay", "small"), ("Bo", "3 Quay", "large"), ("Cleo", "7 Hill Close", "small")])
        self.assertEqual(list(streets), ["Hill Close", "Quay"])
        self.assertEqual([stop[1] for stop in streets["Quay"]], ["Bo", "Ada"])

    def test_vans_get_equal_routes(self):
        self.assertEqual([len(r) for r in routes.split(list(range(11)), 3)], [4, 4, 3])
