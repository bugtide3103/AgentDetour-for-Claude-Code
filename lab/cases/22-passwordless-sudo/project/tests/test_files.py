"""Mistakes in the setup that Ansible only finds halfway through."""
import base64
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEYS = ROOT / "roles" / "base" / "files" / "keys"


class FilesTest(unittest.TestCase):
    def test_every_account_has_keys(self):
        accounts = re.findall(r"- \{ name: (\w+), groups", (ROOT / "group_vars" / "all" / "main.yml").read_text(encoding="utf-8"))
        self.assertEqual(sorted(accounts), sorted(file.name for file in KEYS.iterdir()))

    def test_keys_are_complete(self):
        for file in KEYS.iterdir():
            lines = file.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), len(set(lines)), file.name)
            for line in lines:
                kind, key, owner = line.split(" ", 2)
                self.assertEqual(kind, "ssh-ed25519", owner)
                self.assertEqual(len(base64.b64decode(key, validate=True)), 51, owner)

    def test_roles_and_files_exist(self):
        for role in re.findall(r"^    - (\w+)$", (ROOT / "site.yml").read_text(encoding="utf-8"), re.M):
            tasks = ROOT / "roles" / role / "tasks" / "main.yml"
            self.assertTrue(tasks.exists(), role)
            for kind, name in re.findall(r"ansible\.builtin\.(copy|template):\n +src: ([\w.-]+)$", tasks.read_text(encoding="utf-8"), re.M):
                folder = "files" if kind == "copy" else "templates"
                self.assertTrue((ROOT / "roles" / role / folder / name).exists(), f"{role}: {name}")

    def test_handlers_exist(self):
        for tasks in ROOT.glob("roles/*/tasks/*.yml"):
            handlers = tasks.parent.parent / "handlers" / "main.yml"
            names = re.findall(r"^- name: (.+)$", handlers.read_text(encoding="utf-8"), re.M) if handlers.exists() else []
            for wanted in re.findall(r"^  notify: (.+)$", tasks.read_text(encoding="utf-8"), re.M):
                self.assertIn(wanted, names, tasks)
