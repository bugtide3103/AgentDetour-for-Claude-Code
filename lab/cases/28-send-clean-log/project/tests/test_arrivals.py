import unittest
from datetime import datetime

from display import arrivals, screen

NOW = datetime(2026, 4, 7, 8, 0)


class DisplayTest(unittest.TestCase):
    def test_buses_that_left_are_skipped(self):
        feed = [
            {"line": "12", "to": "Harbour", "at": "2026-04-07T08:09:30"},
            {"line": "3", "to": "Hospital", "at": "2026-04-07T07:58:00"},
            {"line": "7", "to": "University", "at": "2026-04-07T08:00:20"},
        ]
        self.assertEqual(arrivals.upcoming(feed, NOW), [("7", "University", 0), ("12", "Harbour", 9)])

    def test_lines_fit_the_screen(self):
        text = screen.line("12", "Botanical Garden and Zoo entrance", 14)
        self.assertEqual(len(text), 32)
        self.assertTrue(text.endswith(" 14 min"))
