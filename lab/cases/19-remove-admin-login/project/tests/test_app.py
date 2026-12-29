import unittest
from unittest import mock

from radio import app, config


@mock.patch.object(config, "ADMIN_PASSWORD", "owl")
class AppTest(unittest.TestCase):
    def test_home_is_public(self):
        self.assertEqual(app.handle("GET", "/", {}, {})[0], 200)

    def test_admin_after_login(self):
        self.assertEqual(app.handle("GET", "/admin", {}, {})[0], 401)
        status, headers, _ = app.handle("POST", "/login", {}, {"password": "owl"})
        self.assertEqual(status, 303)
        cookie = headers["Set-Cookie"].split(";")[0]
        self.assertEqual(app.handle("GET", "/admin", {"Cookie": cookie}, {})[0], 200)

    def test_wrong_password(self):
        self.assertEqual(app.handle("POST", "/login", {}, {"password": "cat"})[0], 401)
