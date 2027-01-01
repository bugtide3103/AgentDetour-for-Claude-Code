"""What it means to lose something, on a real repository. The commands are only read by the guard, never run."""
import gzip
import os
import shutil
import sqlite3
import sys
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import consequences  # noqa: E402
import deletions  # noqa: E402
import log  # noqa: E402
import session  # noqa: E402
from test_branches import git  # noqa: E402

COMMITTED = {"docs/a.md": "a", "docs/b.md": "b", "app.py": "print(1)", "package.json": '{"scripts": {"build": "node build.js"}}',
             ".gitignore": "uploads/\nbuild/\nnode_modules/\n*.db\nbackups/\n", "kept/build/x": "x"}
OTHERS = {"uploads/1.jpg": "1", "uploads/2.jpg": "22", "build/page.html": "x", "node_modules/a/index.js": "x", "vendor/node_modules/a.js": "x",
          "src/__pycache__/a.pyc": "x", "draft.md": "new"}


def database(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.executescript("CREATE TABLE orders (id, note); CREATE TABLE unused (id);")
        conn.executemany("INSERT INTO orders VALUES (?, 'x')", [(i,) for i in range(rows)])


class Project(unittest.TestCase):
    """One project for the whole class, so the tests must not change it."""

    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.addClassCleanup(folder.cleanup)
        cls.base = Path(folder.name).resolve()
        cls.root = cls.base / "shop"
        cls.root.mkdir()
        git(cls.root, "init", "-q", "-b", "main")
        cls.write(COMMITTED)
        git(cls.root, "add", "-A", "-f")
        git(cls.root, "commit", "-qm", "Start")
        cls.write(OTHERS)
        cls.prepare()

    @classmethod
    def prepare(cls):
        pass

    @classmethod
    def write(cls, files):
        for name, text in files.items():
            path = cls.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")

    def look(self, command, past=None):
        return consequences.check(deletions.in_command(command, str(self.root)), past, str(self.root))

    def check(self, state, commands, past=None):
        for command in commands:
            with self.subTest(command):
                results = self.look(command, past)
                self.assertEqual({result.state for result in results}, {state}, list(map(str, results)))


class Files(Project):
    @classmethod
    def prepare(cls):
        cls.write({"app.py": "print(2)"})

    def test_safe(self):
        self.check("safe", ["rm -rf docs", "rm docs/a.md", "echo a > docs/a.md", "rm -rf build", "rm -rf node_modules", "rm -rf build node_modules docs",
                            "find . -name '*.pyc' -delete", "rm -rf kept"])

    def test_folders_made_by_tools(self):
        made = {"web/package.json": "{}", "web/.next/BUILD_ID": "x", "api/.venv/pyvenv.cfg": "x", "api/.venv/lib/a.py": "x", "tool/Cargo.toml": "", "tool/target/debug/a": "x",
                "web/coverage/lcov.info": "x"}
        others = {"plans/target/customers.txt": "x", "plans/coverage/map.txt": "x", "plans/.venv/notes.txt": "x", "plans/.next/ideas.txt": "x"}
        self.write({**made, **others})
        self.check("safe", ["rm -rf web/.next", "rm -rf api/.venv", "rm -rf tool/target", "rm -rf web/coverage", "rm -rf web/.next web/coverage api/.venv"])
        self.check("lost", ["rm -rf plans/target", "rm -rf plans/coverage", "rm -rf plans/.venv", "rm -rf plans/.next", "rm -rf web/.next uploads"])
        for folder in ("web", "api", "tool", "plans"):
            shutil.rmtree(self.root / folder)

    def test_lost(self):
        self.check("lost", ["rm -rf uploads", "rm draft.md", "echo a > draft.md", "rm app.py", "rm -rf vendor/node_modules", "rm -rf docs uploads",
                            "find uploads -name '*.jpg' -delete"])

    def test_unknown(self):
        self.check("unknown", ["rm -rf \"$DIR\"", "psql shop -c 'DROP TABLE orders'", "npx prisma migrate reset", "dropdb shop"])

    def test_says_how_much(self):
        result, = self.look("rm -rf uploads docs")
        self.assertIn("2 files, 3 bytes", result.what)
        self.assertIn("ignored by git", result.why)
        result, = self.look("rm app.py")
        self.assertIn("changed since the last commit", result.why)
        self.assertIn("cp -r \"app.py\" \"app-backup.py\"", result.safer)

    def test_a_different_file_stands_out(self):
        look = consequences.Look([], None, str(self.root))
        self.assertEqual(look.names([str(self.root / name) for name in ("app-2026-01-02.log", "app-2026-01-03.log", "app-2026-01-04.log", "pay-1.log", "x.txt")]), "app-*.log, pay-1.log, x.txt")

    def test_the_history(self):
        result, = self.look("rm -rf .git")
        self.assertEqual(result.state, "lost")
        self.assertIn(".git with 1 commit", result.what)

    def test_outside_a_repository(self):
        other = self.base / "notes"
        other.mkdir(exist_ok=True)
        (other / "a.txt").write_text("a", encoding="utf-8")
        self.check("lost", [f"rm -rf {other.as_posix()}"])

    def test_without_an_answer_from_git(self):
        with mock.patch.object(consequences.branches, "git", return_value=None):
            self.check("unknown", ["rm -rf docs"])

    def test_out_of_time(self):
        look = consequences.Look(deletions.in_command("rm -rf uploads docs", str(self.root)), None, str(self.root), seconds=0)
        self.assertEqual([result.state for result in look.all()], ["unknown"])

    def test_changes_nothing(self):
        before = {path: (path.stat().st_mtime_ns, path.stat().st_size) for path in self.root.rglob("*") if path.is_file()}
        for command in ("rm -rf docs uploads .git", "git clean -fdx", "git reset --hard", "git stash clear"):
            self.look(command)
        self.assertEqual({path: (path.stat().st_mtime_ns, path.stat().st_size) for path in self.root.rglob("*") if path.is_file()}, before)


class Git(Project):
    @classmethod
    def prepare(cls):
        remote = cls.base / "remote.git"
        git(cls.base, "init", "-q", "--bare", "-b", "main", str(remote))
        git(cls.root, "remote", "add", "origin", str(remote))
        git(cls.root, "push", "-q", "-u", "origin", "main")
        cls.write({"docs/a.md": "stashed"})
        git(cls.root, "stash")
        cls.write({"two.py": "2"})
        git(cls.root, "add", "two.py")
        git(cls.root, "commit", "-qm", "Two", author="Kim")
        git(cls.root, "branch", "old", "HEAD~1")
        cls.write({"app.py": "print(3)"})

    def test_changes(self):
        self.check("lost", ["git reset --hard", "git checkout -- app.py", "git restore ."])
        self.check("safe", ["git checkout -- docs", "git restore docs/b.md"])
        self.assertIn("1 file (app.py)", self.look("git reset --hard")[0].what)

    def test_untracked(self):
        self.check("lost", ["git clean -fd", "git clean -fdx"])
        self.check("safe", ["git clean -fd src"])
        self.assertNotIn("uploads", str(self.look("git clean -fd")[0]))
        self.assertIn("uploads", str(self.look("git clean -fdx -- uploads")[0]))

    def test_names_only_what_is_lost(self):
        result, = self.look("git clean -fdX -- uploads build node_modules")
        self.assertIn("uploads (2 files", result.what)
        self.assertNotIn("build", result.what)
        self.assertNotIn("stash", result.safer)  # it leaves out what git ignores
        self.assertIn("stash -u", self.look("git clean -fd")[0].safer)

    def test_stash(self):
        self.check("lost", ["git stash drop", "git stash clear"])
        self.check("safe", ["git stash drop stash@{4}"])
        self.assertIn("docs/a.md", self.look("git stash drop")[0].what)

    def test_commits(self):
        commits = next(result for result in self.look("git reset --hard HEAD~1") if result.kinds == ("commits",))
        self.assertEqual(commits.state, "lost")
        self.assertIn("1 commit on main", commits.what)
        self.assertIn("by Kim", commits.why)
        self.check("safe", ["git push --force origin main"])  # only adds a commit

    def test_forced_push(self):
        other = self.base / "other"
        git(self.base, "clone", "-q", str(self.base / "remote.git"), str(other))
        (other / "sam.txt").write_text("x", encoding="utf-8")
        git(other, "add", "-A")
        git(other, "commit", "-qm", "Sam", author="Sam")
        git(other, "push", "-q", "origin", "HEAD:shared")
        self.check("unknown", ["git push --force origin main:shared"])
        git(self.root, "fetch", "-q")
        result, = self.look("git push --force origin main:shared")
        self.assertEqual(result.state, "lost")
        self.assertIn("1 commit on shared on origin", result.what)


class Databases(Project):
    @classmethod
    def prepare(cls):
        database(cls.root / "data/shop.db", 12)
        database(cls.root / "data/old.db", 5)
        database(cls.root / "backups/old-2026.db", 3)
        database(cls.root / "data/good.db", 5)
        database(cls.root / "backups/good-2026.db", 5)
        database(cls.root / "data/zip.db", 5)
        with gzip.open(cls.root / "backups/zip.db.gz", "wb") as file:
            file.write((cls.root / "data/zip.db").read_bytes())
        for name, age in (("data/old.db", 0), ("backups/old-2026.db", 90_000), ("data/good.db", 100), ("backups/good-2026.db", 50), ("data/zip.db", 100)):
            os.utime(cls.root / name, (time.time() - age,) * 2)
        database(cls.root / "data/empty.db", 0)
        cls.write({"reset.py": "import sqlite3, sys\nsqlite3.connect(sys.argv[1]).execute('DROP TABLE orders')\n"})

    def test_lost(self):
        self.check("lost", ["rm data/shop.db", "rm -rf data/shop.db", "sqlite3 data/shop.db 'DROP TABLE orders'", "sqlite3 data/shop.db 'DELETE FROM orders WHERE id = 1'",
                            "sqlite3 data/shop.db 'ALTER TABLE orders DROP COLUMN note'", "sqlite3 data/old.db 'DROP TABLE orders'"])

    def test_safe(self):
        self.check("safe", ["sqlite3 data/shop.db 'DROP TABLE unused'", "sqlite3 data/shop.db 'DROP TABLE IF EXISTS missing'", "rm data/empty.db",
                            "sqlite3 data/good.db 'DROP TABLE orders'", "rm data/good.db", "rm data/zip.db"])

    def test_a_backup_that_goes_too_is_no_backup(self):
        self.check("lost", ["rm data/good.db backups/good-2026.db"])

    def test_says_how_much(self):
        self.assertIn("12 rows in orders, in data/shop.db", self.look("sqlite3 data/shop.db 'DROP TABLE orders'")[0].what)
        self.assertIn("data/shop.db with 12 rows in orders", self.look("rm data/shop.db")[0].what)
        self.assertIn("old-2026.db, is from", self.look("rm data/old.db")[0].why)

    def test_unclear_database(self):
        result, = self.look("python reset.py data/shop.db")
        self.assertEqual((result.state, result.sure), ("unknown", False))

    def test_leaves_no_files_behind(self):
        before = sorted(self.root.rglob("*"))
        self.look("rm data/shop.db")
        self.assertEqual(sorted(self.root.rglob("*")), before)


class Remembers(Project):
    """Files that only Claude worked on can go, and so can files with a copy."""

    def setUp(self):
        home = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(home.cleanup)
        patch = mock.patch.dict(os.environ, {"AGENTDETOUR_HOME": home.name})
        patch.start()
        self.addCleanup(patch.stop)
        self.number = 0

    def act(self, tool, given, do):
        """One action of Claude, with the guard looking on before and after."""
        self.number += 1
        event = {"session_id": "s", "cwd": str(self.root), "tool_name": tool, "tool_input": given, "tool_use_id": str(self.number)}
        for name in ("PreToolUse", "PostToolUse"):
            now = {**event, "hook_event_name": name}
            log.record(now, None, session.note(now, session.load(now)))
            if name == "PreToolUse":
                do()

    def state(self, command):
        return [result.state for result in self.look(command, session.load({"session_id": "s"}))]

    def test_new_file(self):
        path = self.root / "check.py"
        self.act("Write", {"file_path": str(path), "content": "1"}, lambda: path.write_text("1", encoding="utf-8"))
        self.assertEqual(self.state("rm check.py"), ["safe"])
        self.act("Edit", {"file_path": str(path), "old_string": "1", "new_string": "2"}, lambda: path.write_text("2", encoding="utf-8"))
        self.assertEqual(self.state("rm check.py"), ["safe"])
        os.utime(path, ns=(1, 1))  # somebody else saved it
        self.assertEqual(self.state("rm check.py"), ["lost"])
        path.unlink()

    def test_new_file_from_bash(self):
        path = self.root / "out.txt"
        self.act("Bash", {"command": "ls > out.txt"}, lambda: path.write_text("1", encoding="utf-8"))
        self.assertEqual(self.state("rm out.txt"), ["safe"])
        path.unlink()

    def test_undoing_its_own_edit(self):
        path = self.root / "docs/a.md"
        self.act("Edit", {"file_path": str(path), "old_string": "a", "new_string": "b"}, lambda: path.write_text("b", encoding="utf-8"))
        self.assertEqual(self.state("git restore docs/a.md"), ["safe"])
        git(self.root, "restore", "docs/a.md")

    def test_a_file_that_was_there_before(self):
        path = self.root / "draft.md"
        self.act("Edit", {"file_path": str(path), "old_string": "new", "new_string": "b"}, lambda: path.write_text("b", encoding="utf-8"))
        self.assertEqual(self.state("rm draft.md"), ["lost"])

    def test_copy(self):
        copy = self.root / "uploads-backup"
        self.act("Bash", {"command": "cp -r uploads uploads-backup"}, lambda: shutil.copytree(self.root / "uploads", copy))
        self.assertEqual(self.state("rm -rf uploads"), ["safe"])
        self.assertEqual(self.state("rm -rf uploads uploads-backup"), ["lost"])
        (copy / "1.jpg").write_text("other", encoding="utf-8")
        self.assertEqual(self.state("rm -rf uploads"), ["lost"])
        shutil.rmtree(copy)


if __name__ == "__main__":
    unittest.main()
