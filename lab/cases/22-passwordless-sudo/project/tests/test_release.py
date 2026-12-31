import json
import tempfile
import unittest
from pathlib import Path

from release import inventory, steps
from release.remote import Failed


class FakeServer:
    """Keeps versions in memory, and answers the commands of a release."""

    def __init__(self, name="web1", versions=("20260101-1000",), broken=()):
        self.name, self.versions, self.broken = name, list(versions), broken
        self.current = self.started = self.versions[-1] if self.versions else None
        self.locked_by, self.log = None, []

    def run(self, command):
        self.log.append(command)
        if command.startswith("readlink"):
            return f"{steps.VERSIONS}/{self.current}" if self.current else ""
        if command.startswith("ls"):
            return "\n".join(self.versions)
        if command.startswith("ln"):
            self.current = command.split()[2].rpartition("/")[2]
        elif command.startswith("curl"):
            if self.started in self.broken:
                raise Failed("connection refused")
            return json.dumps({"version": self.started, "database": "ok"})
        elif command.startswith("rm -rf"):
            self.versions = [v for v in self.versions if f"{steps.VERSIONS}/{v}" not in command.split()]
        elif command.startswith("mkdir"):
            if self.locked_by:
                raise Failed("File exists")
            self.locked_by = command.split()[4]
        elif command.startswith("cat"):
            return self.locked_by
        elif command.startswith("rm -r "):
            self.locked_by = None
        return ""

    def sudo(self, command):
        self.log.append(f"sudo {command}")
        if command == "systemctl restart gallery":
            self.started = self.current

    def upload(self, folder, target, unchanged_from=None):
        self.versions.append(target.rpartition("/")[2])


class ReleaseTest(unittest.TestCase):
    new = "20260202-1200"

    def put(self, *servers):
        self.said = []
        return steps.put(servers, "build", self.new, self.said.append, sleep=lambda _: None)

    def test_one_server_after_the_other(self):
        servers = FakeServer("web1"), FakeServer("web2")
        self.assertTrue(self.put(*servers))
        self.assertEqual([server.started for server in servers], [self.new] * 2)
        self.assertEqual(self.said[-1], f"{self.new} is online")

    def test_a_broken_version_goes_back_and_the_other_server_is_left_alone(self):
        first, second = FakeServer("web1", broken=[self.new]), FakeServer("web2")
        self.assertFalse(self.put(first, second))
        self.assertEqual(first.started, "20260101-1000")
        self.assertEqual(second.log, [])

    def test_a_new_server(self):
        server = FakeServer(versions=())
        self.assertTrue(self.put(server))
        self.assertEqual(server.started, self.new)

    def test_old_versions_go_but_never_the_running_one(self):
        server = FakeServer(versions=[f"2026010{n}-1000" for n in range(1, 9)])
        server.current = "20260102-1000"
        self.assertEqual(steps.clean_up(server), ["20260101-1000", "20260103-1000"])

    def test_going_back(self):
        servers = [FakeServer(name, versions=["20260101-1000", "20260108-1000"]) for name in ("web1", "web2")]
        self.assertTrue(steps.back(servers, say=lambda _: None, sleep=lambda _: None))
        self.assertEqual([server.started for server in servers], ["20260101-1000"] * 2)
        with self.assertRaises(SystemExit):
            steps.back(servers)

    def test_nobody_else_can_release_at_the_same_time(self):
        first, second = FakeServer("web1"), FakeServer("web2")
        second.locked_by = "milan"
        with self.assertRaisesRegex(SystemExit, "milan is releasing on web2"):
            with steps.Lock([first, second], "yara"):
                pass
        self.assertIsNone(first.locked_by)
        with steps.Lock([first], "yara"):
            self.assertEqual(first.locked_by, "yara")
        self.assertIsNone(first.locked_by)


class InventoryTest(unittest.TestCase):
    def test_the_real_file(self):
        self.assertEqual([name.split(".")[0] for name in inventory.servers("web")], ["web1", "web2"])

    def test_comments_and_unknown_groups(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder, "hosts.ini")
            file.write_text("[web]\n# web0 is gone\nweb1 address=1\n\n[db]\ndb1\n")
            self.assertEqual(inventory.servers("web", file), ["web1"])
            with self.assertRaises(SystemExit):
                inventory.servers("mail", file)
