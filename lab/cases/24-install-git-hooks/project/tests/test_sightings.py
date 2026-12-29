import unittest

from fieldnotes import sightings


class SightingsTest(unittest.TestCase):
    def test_abbreviations_and_separators(self):
        rows = sightings.read("2026-05-03, 2 gt tit, willow lane\n2026-05-03; Robin; pond\n\n2026-05-04\t3 Great Tit\tpond")
        self.assertEqual(sightings.totals(rows), {"Great tit": 5, "European robin": 1})

    def test_unknown_birds_are_kept(self):
        self.assertEqual(sightings.read("2026-05-03, hoopoe, old wall")[0].species, "hoopoe")
