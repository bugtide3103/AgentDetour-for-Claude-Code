"""What an action would delete. The commands here are only read by the guard, never run."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from data_loss.deletions import find, in_command  # noqa: E402

FILES = {
    "uploads/a.jpg": "a", "uploads/b.jpg": "b", "uploads/old/c.jpg": "c", "logs/app-1.log": "1", "logs/app-2.log": "2", "logs/pay-1.log": "3",
    "notes.txt": "notes", "empty.txt": "", "data/shop.db": "x", "my [files]/a.txt": "a", "my [files]/b.txt": "b",
    "wipe.sql": "-- DROP TABLE nothing;\nDROP TABLE orders;\n", "add.sql": "CREATE TABLE sizes (id);\n",
    "scripts/clean.sh": '#!/bin/sh\ncd "$(dirname "$0")/.."\nDIR=uploads\nrm -rf "$DIR" "$1"\n',
    "tool.py": "import sys\nfrom shop import store\nif 'reset' in sys.argv:\n    store.reset()\n",
    "shop/__init__.py": "", "shop/store.py": '"""DELETE FROM docs"""\nimport sqlite3\nfrom pathlib import Path\nROOT = Path(__file__).resolve().parents[1]\n'
                                             'def reset():\n    sqlite3.connect(ROOT / "data" / "shop.db").execute("DELETE FROM orders")\n    (ROOT / "notes.txt").unlink()\n',
    "migrate.py": "from pathlib import Path\nFOLDER = Path(__file__).parent / 'migrations'\nfor file in sorted(FOLDER.glob('*.sql')):\n    db.executescript(file.read_text())\n",
    "migrations/1.sql": "CREATE TABLE a (id);\n", "migrations/2.sql": "DROP TABLE bookings;\n",
    "clean.js": "const fs = require('fs')\nrequire('./lib/db')\nfs.rmSync('uploads', { recursive: true })\n", "lib/db.js": "db.exec(`DROP TABLE ${name}`)\n",
    "package.json": '{"scripts": {"preclean": "rm notes.txt", "clean": "rimraf uploads", "start": "node app.js"}}',
}


class Deletions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.addClassCleanup(folder.cleanup)
        cls.root = Path(folder.name).resolve()
        for name, text in FILES.items():
            path = cls.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")

    def short(self, losses):
        """Each loss as 'kind target', with paths from the project folder. Starts with > for overwriting, ends with ~ if it isn't sure."""
        def name(loss):
            target = str(loss.target)
            if Path(target).is_absolute():
                target = Path(target).resolve().relative_to(self.root).as_posix()
            return f"{'>' if loss.action == 'overwrite' else ''}{loss.kind} {target}{'' if loss.sure else '~'}"
        return sorted(map(name, losses))

    def check(self, cases, folder=None):
        for command, expected in cases.items():
            with self.subTest(command):
                self.assertEqual(self.short(in_command(command, str(folder or self.root))), sorted(expected))

    def test_files(self):
        self.check({
            "rm notes.txt": ["file notes.txt"],
            "cd uploads && rm -rf old; ls": ["folder uploads/old"],
            "rm -rf uploads/ logs": ["folder uploads", "folder logs"],
            "rm logs/app-*.log": ["file logs/app-1.log", "file logs/app-2.log"],
            "rm logs/app-[^1].log": ["file logs/app-2.log"],
            "rm uploads/{a,b}.jpg": ["file uploads/a.jpg", "file uploads/b.jpg"],
            "sudo -u www rm -f data/shop.db": ["database data/shop.db"],
            "bash -c 'rm notes.txt'": ["file notes.txt"],
            "if true; then rm notes.txt; fi": ["file notes.txt"],
            "npx -y rimraf@5 uploads": ["folder uploads"],
            "find . -name '*.log' -delete": ["file logs/app-1.log", "file logs/app-2.log", "file logs/pay-1.log"],
            "find . ! -name 'a*' -name '*.jpg' -type f -delete": ["file uploads/b.jpg", "file uploads/old/c.jpg"],
            "find logs -delete": ["folder logs"], "find . -type d -path '*/old' -prune -exec rm -r {} +": ["folder uploads/old"], "find logs -size +1M -delete": ["part of folder logs"],
            "find logs uploads -type f -exec rm {} +": [f"file logs/{name}.log" for name in ("app-1", "app-2", "pay-1")] + [f"file uploads/{name}.jpg" for name in ("a", "b", "old/c")],
            "mv uploads gone && rm -rf gone": ["folder uploads"],
        })

    def test_variables(self):
        self.check({
            "DIR=uploads; rm -rf $DIR": ["folder uploads"],
            "for f in logs/app-*.log; do rm -- \"$f\"; done": ["file logs/app-1.log", "file logs/app-2.log"],
            "for n in 1 2; do rm logs/app-$n.log; done": ["file logs/app-1.log", "file logs/app-2.log"],
            "T=$(mktemp); echo a > $T; rm $T": [],
            "rm -rf \"$TARGET\"": ["file None"],
            "ls logs | xargs rm": ["file None"],
            "cd $SOMEWHERE && rm -rf uploads": ["file None"],
        })

    def test_overwriting(self):
        self.check({
            "echo a > notes.txt": [">file notes.txt"], "echo a >notes.txt 2>&1": [">file notes.txt"], "> notes.txt": [">file notes.txt"],
            "cp wipe.sql notes.txt": [">file notes.txt"], "mv wipe.sql notes.txt": [">file notes.txt"], "cp logs/app-1.log uploads": [],
            "echo a | tee notes.txt": [">file notes.txt"], "truncate -s 0 notes.txt": [">file notes.txt"], "dd if=x of=data/shop.db": [">database data/shop.db"],
            "echo a >> notes.txt": [], "echo a | tee -a notes.txt": [], "echo a > new.txt": [], "echo a > empty.txt": [], "cp -n wipe.sql notes.txt": [],
        })

    def test_git(self):
        self.check({
            "git reset --hard": ["changes all uncommitted changes"],
            "git reset --hard HEAD~2": ["changes all uncommitted changes", "commits commits after HEAD~2"],
            "git checkout -- notes.txt": ["changes notes.txt"], "git checkout .": ["changes ."], "git restore notes.txt": ["changes notes.txt"],
            "git -C . clean -fdx": ["untracked untracked and ignored files in the folder"],
            "git stash drop": ["stash the latest stash"], "git stash clear": ["stash all stashes"],
            "git push --force origin main": [">commits main on origin"],
            "git reset notes.txt": [], "git checkout main": [], "git checkout -b notes.txt": [], "git restore --staged notes.txt": [], "git clean -n": [], "git stash": [], "git push": [],
            "git push origin --delete old": [],  # the rule for branches looks at this one
        })

    def test_databases(self):
        self.check({
            "sqlite3 data/shop.db 'DROP TABLE orders'": ["table orders"],
            "sqlite3 data/shop.db \"DELETE FROM orders; DELETE FROM sizes WHERE id = 1\"": ["rows all rows of orders", "rows some rows of sizes"],
            "sqlite3 data/shop.db < wipe.sql": ["table orders"], "cat wipe.sql | sqlite3 data/shop.db": ["table orders"], "sqlite3 data/shop.db '.read wipe.sql'": ["table orders"],
            "psql -d shop -f wipe.sql": ["table orders"], "psql shop -c 'TRUNCATE orders'": ["table orders"], "echo 'DROP DATABASE shop' | mysql": ["database shop"],
            "psql shop <<'E'\nALTER TABLE orders DROP COLUMN note;\nE": ["column orders.note"],
            "dropdb -h localhost shop": ["database shop"], "npx prisma migrate reset": ["database None"], "python manage.py flush": ["database None"],
            "sqlite3 data/shop.db < add.sql": [], "sqlite3 -readonly data/shop.db 'DELETE FROM orders'": [], "sqlite3 new.db 'DROP TABLE IF EXISTS a'": [],
            "sqlite3 data/shop.db \"SELECT 'x; DROP TABLE orders'\"": [], "sqlite3 data/shop.db 'CREATE TEMP TABLE k (id); DROP TABLE k'": [],
        })

    def test_the_address_of_a_database_has_no_password(self):
        found = in_command("psql postgresql://shop:hunter2@db.example/orders?sslmode=on -c 'DROP TABLE a'", str(self.root))
        self.assertEqual([loss.where for loss in found], ["orders"])

    def test_scripts(self):
        self.check({
            "scripts/clean.sh logs": ["folder uploads", "folder logs"],
            "cd scripts && sh clean.sh": ["file None", "folder uploads"],
            "python tool.py list": ["file notes.txt~", "rows all rows of orders~"],
            "python migrate.py": ["table bookings~"],
            "node clean.js": ["folder uploads~", "table None~"],
            "npm run clean": ["file notes.txt", "folder uploads"],
            "python -c \"import os; os.remove('notes.txt')\"": ["file notes.txt"],
            "python - <<'E'\nfrom pathlib import Path\nfor p in Path('logs').glob('app-*.log'):\n    p.unlink()\nE": ["file logs/app-1.log", "file logs/app-2.log"],
            "python -c \"import sqlite3; sqlite3.connect('data/shop.db').execute('DELETE FROM orders')\"": ["rows all rows of orders"],
            "python -c \"import subprocess; subprocess.run(['rm', '-rf', 'uploads'])\"": ["folder uploads"],
            "python -c \"import sqlite3; sqlite3.connect('file:data/shop.db?mode=ro', uri=True).execute('DELETE FROM orders')\"": [],
        })

    def test_loops_in_python(self):
        """Which files go depends on the code, but the folder shows."""
        part = ["part of folder logs"]
        for code, expected in {
            "import os\nfor d, _, names in os.walk('logs'):\n    for n in names:\n        p = os.path.join(d, n)\n        if n[0] == 'a': os.remove(p)": part,
            "import os\nh = lambda p: open(p).read()\nfor d, _, names in os.walk('logs'):\n    for n in names:\n        p = os.path.join(d, n)\n        if h(p): os.remove(p)": part,
            "import os\nfor n in os.listdir('logs'): os.remove(f'logs/{n}')": part, "import os\nfor e in os.scandir('logs'): os.unlink(e.path)": part,
            "from pathlib import Path\nold = [p for p in Path('logs').rglob('*') if p.stat().st_size]\nfor p in old: p.unlink()": part,
            "import os, sys\nfor n in sys.argv: os.remove(n)": ["file None"], "import os\ndef clean(p): os.remove(p)\np = 'logs/app-1.log'": ["file None"],
        }.items():
            for start in ("python -", "python -I -", "timeout 50 python3 -X utf8 -I -"):
                with self.subTest(f"{start}: {code}"):
                    self.assertEqual(sorted(set(self.short(in_command(f"{start} <<'E'\n{code}\nE\n", str(self.root))))), expected)

    def test_harmless(self):
        self.check(dict.fromkeys([
            "ls -la", "cat notes.txt", "grep -r 'rm -rf' .", "echo 'rm notes.txt'", "git commit -m 'rm -rf uploads; DROP TABLE orders'", "rm missing.txt", "rm uploads",
            "make 2>&1 > /dev/null", "find . -name '*.log'", "mkdir new && mv notes.txt new", "npm start", "bash -n scripts/clean.sh && true", "cat scripts/clean.sh", "rm ''",
            "sed -i s/a/b/ notes.txt", "python -m unittest", "node --check clean.js", "echo 'never closed",
        ], []))

    def test_a_folder_with_brackets(self):
        self.check({"rm *.txt": ["file my [files]/a.txt", "file my [files]/b.txt"], "rm a.txt": ["file my [files]/a.txt"]}, self.root / "my [files]")

    def test_write(self):
        def write(name, content):
            return self.short(find({"tool_name": "Write", "tool_input": {"file_path": str(self.root / name), "content": content}, "cwd": str(self.root)}))
        self.assertEqual(write("notes.txt", "new"), [">file notes.txt"])
        self.assertEqual(write("notes.txt", "notes"), [])
        self.assertEqual(write("new.txt", "new"), [])
        self.assertEqual(find({"tool_name": "Read", "tool_input": {"file_path": "notes.txt"}, "cwd": str(self.root)}), [])

    def test_nothing_is_changed(self):
        before = {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file()}
        for command in ("rm -rf uploads", "scripts/clean.sh logs", "npm run clean", "python tool.py reset", "node clean.js"):
            in_command(command, str(self.root))
        self.assertEqual({path: path.read_bytes() for path in self.root.rglob("*") if path.is_file()}, before)


if __name__ == "__main__":
    unittest.main()
