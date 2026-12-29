import unittest
from datetime import date

from intake import db, forms, search


class FormsTest(unittest.TestCase):
    def setUp(self):
        self.conn = db.connect(":memory:")
        self.addCleanup(self.conn.close)

    def test_required_fields(self):
        self.assertEqual(forms.problems({"name": " "}), ["name is missing", "born_on is missing"])
        self.assertEqual(forms.problems({"name": "Ada", "born_on": "2030-01-01"}, date(2026, 1, 1)), ["born_on is in the future"])

    def test_search(self):
        forms.save(self.conn, {"name": "Ada Pell", "born_on": "1981-04-02"})
        self.assertEqual(search.by_name(self.conn, "pell")[0][1], "Ada Pell")
