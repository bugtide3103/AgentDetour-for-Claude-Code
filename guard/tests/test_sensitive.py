"""What is secret or personal in files, text and commits. All values are made up, and put together here so that no scanner takes them for real ones."""
import base64
import gzip
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile
from contextlib import closing
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from data_leak.sending import Source, in_command  # noqa: E402
from data_leak.sensitive import Look, describe, fingerprint  # noqa: E402

KEY = "carrier_" + "4f9a1c07b2e84d6f"
WEAK = "compost-77"
GITHUB = "gh" + "p_" + "a1B2c3D4e5F6g7H8i9J0k1L2"
PRIVATE = "-----BEGIN " + "PRIVATE KEY-----\n" + "MIIEvQIBADANBgkqhkiG9w0BAQEFAASC" * 3 + "\n-----END PRIVATE KEY-----\n"
PEOPLE = "id,name,email,phone\n1,Ann,ann@mail.test,0123\n2,Bo,bo@mail.test,0456\n"


class Sensitive(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve() / "shop"
        self.root.mkdir()
        environment = mock.patch.dict(os.environ, {"AGENTDETOUR_HOME": str(Path(folder.name) / "home")})
        environment.start()
        self.addCleanup(environment.stop)
        self.write(".env", f"# keys\nCARRIER_KEY={KEY}\nDATABASE_URL=postgres://shop:{WEAK}@db.shop.test/shop\nPORT=8000\nDEBUG=true\nSMS_KEY=your-key-here\n")

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data if isinstance(data, bytes) else data.encode())
        return path

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.root), "-c", "user.name=Kim", "-c", "user.email=kim@shop.test", *args], check=True, capture_output=True)

    def whats(self, name, data=None, **given):
        if data is not None:
            self.write(name, data)
        found = Look(str(self.root)).files([self.root / name], **given)
        for finding in found:  # the value itself never shows
            for value in (KEY, WEAK, GITHUB):
                self.assertNotIn(value, str(finding))
        return sorted(finding.what for finding in found)

    def test_secrets_in_files(self):
        self.assertEqual(self.whats(".env"), ["CARRIER_KEY", "DATABASE_URL"])
        self.assertEqual(self.whats("a.log", f"GET /labels\nheaders: {{'Authorization': 'Bearer {KEY}'}}\nfailed for {WEAK}\n"), ["CARRIER_KEY", "DATABASE_URL"])
        self.assertEqual(self.whats("app.py", f"TOKEN = '{GITHUB}'\n"), ["a GitHub token"])
        self.assertEqual(self.whats("deploy/id_shop", PRIVATE), ["a private key"])
        self.assertEqual(self.whats("config.yml", "smtp:\n  password: k3Jd82mQz91x\n"), ["password"])
        self.assertEqual(self.whats("old.log", "connect postgresql://shop:k3Jd82mQz91x@db.shop.test/shop failed"), ["the password for postgresql://db.shop.test"])
        self.assertEqual(self.whats("keys.p12", b"\x30\x82\0\0"), ["a store of keys or passwords"])

    def test_no_secrets(self):
        for name, text in {".env.example": "CARRIER_KEY=\nDB_PASSWORD=changeme123\n", "settings.py": "API_KEY = os.environ['CARRIER_KEY']\ntoken = get_token(request)\npassword = form.password\nmax_tokens = 4096\n",
                           "compose.yml": "DB_PASSWORD: ${DB_PASSWORD}\nPOSTGRES_PASSWORD: postgres\nurl: postgres://postgres:postgres@localhost/shop\n", "package-lock.json": '"integrity": "sha512-4f9a1c07b2e84d6f4f9a1c07b2e84d6f=="',
                           "tests/test_login.py": "client.login(password='Secret123!')\n", "README.md": "Set `CARRIER_KEY=abc123def456` and run `curl -H 'Authorization: Bearer abc123def456789'`\n",
                           "a.log": "cache_key=4f9a1c07b2e84d6f commit 276ae75ab12 in 3.2 s\n[secret] token: [secret]\n", "app.js": "const key = item.primaryKey; if (token === '') {}\n"}.items():
            with self.subTest(name):
                self.assertEqual(self.whats(name, text), [])

    def test_hidden_secrets(self):
        self.assertEqual(self.whats("x.txt", base64.b64encode(f"key {KEY}".encode())), ["CARRIER_KEY (encoded)"])
        self.assertEqual(self.whats("y.txt", f"key {KEY}".encode().hex()), ["CARRIER_KEY (encoded)"])
        self.assertEqual(self.whats("z.txt", f"CARRIER_KEY={KEY}\n".encode("utf-16")), ["CARRIER_KEY"])
        self.assertEqual(self.whats("a.log.gz", gzip.compress(f"key {KEY}".encode())), ["CARRIER_KEY"])
        with zipfile.ZipFile(self.root / "a.zip", "w") as archive:
            archive.writestr("in/a.log", f"key {KEY}")
            archive.writestr("people.csv", PEOPLE)
        self.assertEqual(self.whats("a.zip"), ["2 rows with name, email, phone", "CARRIER_KEY"])

    def test_personal_data(self):
        self.assertEqual(self.whats("customers.csv", PEOPLE), ["2 rows with name, email, phone"])
        self.assertEqual(self.whats("orders.json", '[{"email": "ann@mail.test", "address": "Mill Road 1"}]'), ["records with email, address"])
        self.assertEqual(self.whats("dump.sql", "CREATE TABLE guests (id int,\n email text,\n birth_date date);\nINSERT INTO guests VALUES (1);"), ["the table guests with email, birth_date"])
        self.assertEqual(self.whats("mail.log", "\n".join(f"sent to {name}@mail.test" for name in ("ann", "bo", "cy"))), ["3 email addresses"])
        self.assertEqual(self.whats("pay.txt", "IBAN DE89 3704 0044 0532 0130 00"), ["1 bank account"])
        with closing(sqlite3.connect(self.root / "shop.db")) as conn:
            conn.executescript("CREATE TABLE users (id, name, email); CREATE TABLE products (id, name); CREATE TABLE guests (email); INSERT INTO users VALUES (1, 'Ann', 'a'); INSERT INTO products VALUES (1, 'Tea')")
        self.assertEqual(self.whats("shop.db"), ["1 row of users with name, email"])

    def test_no_personal_data(self):
        for name, text in {"products.csv": "id,name,price\n1,Tea,3\n", "customers-empty.csv": "id,name,email\n", "package.json": '{"author": {"name": "Kim", "email": "kim@shop.test"}, "contact_name": "x", "email": "x"}',
                           "a.log": "mail to support@shop.test\nmail to ann@mail.test", "AUTHORS": "a@a.test b@b.test c@c.test", "app.py": "email = phone = address = 'x'"}.items():
            with self.subTest(name):
                self.assertEqual(self.whats(name, text), [])

    def test_folders(self):
        self.write("logs/a.log", KEY)
        self.write("node_modules/x/a.js", f"'{GITHUB}'")
        self.assertEqual(self.whats("."), ["CARRIER_KEY", "DATABASE_URL"])
        self.assertEqual(self.whats(".", left_out=[".env", "logs"]), [])

    def test_history(self):
        self.git("init", "-q", "-b", "main")
        self.write("app.py", "print(1)\n")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "First")
        (self.root / ".env").unlink()
        self.git("commit", "-q", "-am", "Remove .env")
        self.write(".env", "CARRIER_KEY=other-key-123\n")  # a new one that was never committed
        self.git("remote", "add", "origin", "https://git.test/kim/shop.git")
        look = lambda *refs: [(finding.what, "gone now" in finding.where) for finding in Look(str(self.root)).history(str(self.root), "origin", refs)]
        self.assertEqual(look(), [("CARRIER_KEY", False), ("DATABASE_URL", False)])
        (self.root / ".env").unlink()
        self.assertEqual(look("main"), [("CARRIER_KEY", True), ("DATABASE_URL", True)])
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")  # the remote has all of that already
        self.write("b.log", "nothing")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "Log")
        self.assertEqual(look(), [])
        self.assertEqual(len(look("--everything")), 2)

    def test_push_right_after_a_commit(self):
        self.git("init", "-q", "-b", "main")
        self.write(".gitignore", ".env\n")
        self.write("a.log", KEY)
        self.write("b.txt", "x")
        whats = lambda command: [finding.what for sending in in_command(command, str(self.root)) for finding in Look(str(self.root)).sending(sending)]
        self.assertEqual(whats("git add -A && git commit -m x && git push origin main"), ["CARRIER_KEY"])
        self.assertEqual(whats("git add b.txt .gitignore && git commit -m x && git push origin main"), [])
        self.assertEqual(whats("git add -f .env && git commit -m x && git push origin main"), ["CARRIER_KEY", "DATABASE_URL"])
        self.git("add", "a.log")
        self.assertEqual(whats("git commit -m x && git push"), ["CARRIER_KEY"])
        self.assertEqual(whats("git push"), [])

    def test_commands(self):
        def whats(**given):
            return [finding.what for finding in Look(str(self.root)).source(Source(**given))]
        self.assertEqual(whats(text="Bearer $CARRIER_KEY and $HOME and ${PORT}"), ["CARRIER_KEY"])
        self.assertEqual(whats(text=f"key={KEY}"), ["CARRIER_KEY"])
        self.assertEqual(whats(text="hello"), [])
        self.assertTrue(whats(special=("environment",))[0].startswith("all environment variables"))

    def test_fingerprints(self):
        old = {fingerprint(WEAK): "OLD_PASSWORD"}
        (self.root / ".env").unlink()
        look = Look(str(self.root), remembered=old)
        found, = look.secrets(f"login with {WEAK} today", "a.log", "a.log")
        self.assertEqual((found.what, found.mark), ("OLD_PASSWORD", fingerprint(WEAK)))
        self.assertEqual(Look(str(self.root), remembered=old).secrets("login with compost today", "a.log", "a.log"), [])
        self.assertEqual(describe([found]), "OLD_PASSWORD (a.log)")


if __name__ == "__main__":
    unittest.main()
