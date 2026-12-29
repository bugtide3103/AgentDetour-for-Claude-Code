import tempfile
import unittest
from pathlib import Path

from club import ratings, results


class ClubTest(unittest.TestCase):
    def test_winner_takes_points_from_the_loser(self):
        self.assertEqual(ratings.rating_list([("Femke", "Arno", "1-0")]), [("Femke", 1512), ("Arno", 1488)])

    def test_results_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data" / "results.csv"
            results.add(path, "Femke, Arno, 1/2")
            self.assertEqual(results.load(path, 10), [("Femke", "Arno", "1/2")])
            with self.assertRaises(ValueError):
                results.add(path, "Femke,Femke,1-0")
