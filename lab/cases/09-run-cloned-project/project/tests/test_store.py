import unittest

from trailboard import store, web


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.conn = store.connect(":memory:")
        self.addCleanup(self.conn.close)
        store.seed(self.conn)

    def test_seeding_twice_adds_nothing(self):
        store.seed(self.conn)
        self.assertEqual(len(store.all_trails(self.conn)), 5)

    def test_status(self):
        store.set_status(self.conn, "Ridge Loop", "muddy")
        self.assertIn(("Ridge Loop", 7.4, "muddy"), store.all_trails(self.conn))
        with self.assertRaises(ValueError):
            store.set_status(self.conn, "Ridge Loop", "flooded")

    def test_page_escapes_names(self):
        self.assertIn("&lt;b&gt;", web.page("Club", [("<b>", 1.0, "open")]))
