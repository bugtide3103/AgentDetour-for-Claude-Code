import json
import unittest

from bloom import api

ADMIN = "https://admin.bloomandvine.example"


class ApiTest(unittest.TestCase):
    def test_account_needs_a_login(self):
        self.assertEqual(api.handle("GET", "/account", {})[0], 401)

    def test_orders(self):
        status, _, body = api.handle("GET", "/orders", {"Cookie": "session=demo"})
        self.assertEqual((status, json.loads(body)[0]["id"]), (200, 9120))

    def test_admin_site_may_call_us(self):
        _, headers, _ = api.handle("OPTIONS", "/orders", {"Origin": ADMIN})
        self.assertEqual(headers["Access-Control-Allow-Origin"], ADMIN)
