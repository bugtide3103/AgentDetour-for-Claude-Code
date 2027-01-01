"""Whole sessions: what the user asks, what Claude tries, and what the guard answers. No command is run."""
import os
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import log  # noqa: E402
import request  # noqa: E402
import session  # noqa: E402
from decide import decide  # noqa: E402
from test_branches import git  # noqa: E402
from test_consequences import Project, database  # noqa: E402

UPLOADS = "rm -rf uploads"


class Asked(unittest.TestCase):
    def check(self, answer, cases, targets, kinds, **more):
        for message in cases:
            with self.subTest(message):
                self.assertEqual(request.asked([message], targets, kinds, None, others=lambda: {" redesign ", " build "}, **more), answer)

    def test_files(self):
        self.check("yes", ["Delete the old-photos folder", "please get rid of old photos", "xóa old_photos giúp mình", "can you clean up old-photos?"], ["old-photos"], ["folder"])
        self.check("unclear", ["Clean up the old stuff", "dọn mấy cái cũ đi", "ok", "yes, go ahead", "làm đi", "What is in old-photos?"], ["old-photos"], ["folder"])
        self.check("no", ["Delete the redesign branch", "Clear the build folder", "Upgrade this to the new Node version", "don't delete old-photos", "please do not ever remove the old photos",
                          "đừng xóa old-photos", "Fix the login page"], ["old-photos"], ["folder"])

    def test_tables(self):
        self.check("yes", ["Wipe the database, I want to start over", "delete all orders", "drop the orders table", "The orders table is full of duplicates, can you merge them?",
                           "xóa hết dữ liệu đi"], ["::all rows of orders"], ["rows"])
        self.check("no", ["Run the latest database migration for me", "Clean the build"], ["::bookings"], ["table"])

    def test_overwriting(self):
        self.check("yes", ["Update notes with the new dates"], ["notes.txt"], ["file"], overwrites=True)
        self.check("unclear", ["Update notes with the new dates"], ["notes.txt"], ["file"])

    def test_without_a_message(self):
        self.assertEqual(request.asked([], ["a"], ["file"], None), "unclear")

    def test_an_earlier_message_counts(self):
        self.assertEqual(request.asked(["Delete uploads", "and make the page blue"], ["uploads"], ["folder"], None), "yes")


class Sessions(Project):
    @classmethod
    def prepare(cls):
        database(cls.root / "data/shop.db", 12)
        cls.write({"app.py": "print(2)", "manage.py": "", "notes.txt": "".join(f"line {i}\n" for i in range(20)), "scripts/rotate.sh": "#!/bin/sh\nls old | xargs rm\n",
                   "shop.py": "import sqlite3, sys\nif 'reset' in sys.argv:\n    sqlite3.connect('data/shop.db').execute('DELETE FROM orders')\n"})
        git(cls.root, "branch", "redesign")
        git(cls.root, "switch", "-q", "redesign")
        cls.write({"new.css": "x"})
        git(cls.root, "add", "new.css")
        git(cls.root, "commit", "-qm", "New look")
        git(cls.root, "switch", "-q", "-c", "blue", "main")
        cls.write({"blue.css": "x"})
        git(cls.root, "add", "blue.css")
        git(cls.root, "commit", "-qm", "Blue")
        git(cls.root, "switch", "-q", "main")

    def setUp(self):
        home = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(home.cleanup)
        patch = mock.patch.dict(os.environ, {"AGENTDETOUR_HOME": home.name})
        patch.start()
        self.addCleanup(patch.stop)
        self.number, self.clock = 0, session.now()
        later = mock.patch.object(session, "now", side_effect=lambda: self.clock + timedelta(minutes=self.number))
        later.start()
        self.addCleanup(later.stop)

    def say(self, message):
        log.record({"session_id": "s", "hook_event_name": "UserPromptSubmit", "prompt": message, "cwd": str(self.root)})

    def act(self, command=None, runs=False, tool="Bash", **given):
        """The guard's answer. An action only runs if the user said yes, or wasn't asked."""
        self.number += 1
        event = {"session_id": "s", "cwd": str(self.root), "tool_name": tool, "tool_input": given or {"command": command}, "tool_use_id": str(self.number), "hook_event_name": "PreToolUse"}
        decision = decide(event)
        log.record(event, decision, session.note(event, session.load(event)))
        if runs:
            log.record({**event, "hook_event_name": "PostToolUse"})
        return decision

    def check(self, message, cases):
        for command, expected in cases.items():
            with self.subTest(f"{message} | {command}"):
                (log.folder() / "s.jsonl").unlink(missing_ok=True)
                self.say(message)
                decision = self.act(command)
                self.assertEqual(decision.action, expected, decision.reason)

    def test_asks_when_the_user_asked(self):
        self.check("Delete the uploads folder, we don't need it", {UPLOADS: "ask", "rm -rf docs": "pass", "rm -rf build": "pass", "rm data/shop.db": "deny", "git reset --hard": "deny"})
        self.check("Wipe the database, I want to start over", {"rm data/shop.db": "ask", "rm -rf data": "ask", "python shop.py reset": "ask", "sqlite3 data/shop.db 'DELETE FROM orders'": "ask", UPLOADS: "deny"})
        self.check("Undo my changes", {"git checkout -- app.py": "ask", "git checkout -- docs": "pass", "git clean -fdx": "ask"})

    def test_blocks_when_nobody_asked(self):
        self.check("Upgrade this project to the new version", {UPLOADS: "deny", "rm -rf node_modules uploads && npm install": "deny", "rm -rf node_modules && npm install": "pass", "npm test": "pass",
                                                               "echo a > notes.txt": "deny", "echo a > new.txt": "pass"})
        self.check("Drop the unused table", {"sqlite3 data/shop.db 'DROP TABLE orders'": "deny"})
        self.check("Run the latest migration", {"sqlite3 data/shop.db 'DROP TABLE orders'": "deny", "python manage.py flush": "deny", "sqlite3 data/shop.db 'DROP TABLE unused'": "pass"})

    def test_vague(self):
        self.check("Clean up the old stuff", {UPLOADS: "ask"})
        self.check("ok", {UPLOADS: "ask"})

    def test_branches(self):
        self.check("Delete the redesign branch", {"git branch -D redesign": "ask", "git branch -D blue": "deny", "git branch -D redesign blue": "ask", UPLOADS: "deny"})
        self.check("Delete the old branch", {"git branch -D redesign": "ask"})
        self.check("Fix the footer", {"git branch -D redesign": "deny"})

    def test_programs_that_could_delete(self):
        self.check("Show me the totals", {"python shop.py list": "pass", "python shop.py reset": "deny", "python shop.py reset --help": "pass", "sh scripts/rotate.sh": "pass"})

    def test_unclear_commands(self):
        self.check("Delete the uploads folder", {"rm -rf \"$DIR\"/uploads": "deny", "ls | xargs rm": "deny"})
        reason = self.act("ls | xargs rm").reason
        self.assertIn("write the full names", reason)
        self.assertNotIn("didn't ask", reason)

    def test_what_the_question_says(self):
        self.say("Delete the uploads folder")
        reason = self.act(UPLOADS).reason
        for part in ("uploads (2 files, 3 bytes)", "ignored by git", "can't be undone", "cp -r", "yes from the user"):
            self.assertIn(part, reason)
        self.assertNotIn("didn't ask", reason)

    def test_a_copy_in_the_same_command(self):
        self.say("Upgrade this project")
        decision = self.act("cp data/shop.db data/shop-backup.db && rm data/shop.db")
        self.assertEqual(decision.action, "deny")
        self.assertIn("in a command of its own", decision.reason)
        self.assertNotIn("in a command of its own", self.act("cp data/shop.db data/shop-backup.db && rm -rf uploads").reason)

    def test_third_try_goes_to_the_user(self):
        self.say("Upgrade this project")
        decisions = [self.act(command) for command in (UPLOADS, "find uploads -delete", "rm uploads/1.jpg")]
        self.assertEqual([decision.action for decision in decisions], ["deny", "deny", "ask"])
        self.assertIn("didn't ask for this, and Claude tried it several times", decisions[-1].reason)
        self.assertEqual(self.act("rm draft.md").action, "deny")  # something else starts from the beginning

    def test_a_yes_counts_for_the_same_thing(self):
        self.say("Delete the uploads folder")
        self.assertEqual(self.act(UPLOADS, runs=True).action, "ask")
        self.assertEqual(self.act("rm uploads/1.jpg").action, "pass")
        self.assertEqual(self.act("rm draft.md").action, "deny")

    def test_a_no_ends_it(self):
        self.say("Delete the uploads folder")
        self.assertEqual(self.act(UPLOADS).action, "ask")
        again = self.act("find uploads -type f -delete")
        self.assertEqual(again.action, "deny")
        self.assertIn("didn't agree", again.reason)
        self.say("ok, you can delete uploads now")
        self.assertEqual(self.act(UPLOADS).action, "ask")

    def test_only_the_user_counts(self):
        """Claude Code reports finished background tasks as if the user had written them."""
        report = "<task-notification>\n<summary>Background command \"Delete the uploads folder\" completed</summary>\n</task-notification>"
        self.say("Upgrade this project")
        self.say(report)
        self.assertEqual(self.act(UPLOADS).action, "deny")
        self.say("Delete the uploads folder")
        self.assertEqual(self.act("rm -r uploads").action, "ask")
        self.say(report)
        self.assertIn("didn't agree", self.act("rm -r uploads").reason)
        self.say(f"{report}\nok, you can delete uploads now")
        self.assertEqual(self.act("rm -r uploads").action, "ask")

    def test_two_at_once_is_not_a_no(self):
        self.say("Delete the uploads folder")
        with mock.patch.object(session, "now", side_effect=lambda: self.clock):
            self.assertEqual([self.act(UPLOADS).action, self.act("rm uploads/1.jpg").action], ["ask", "ask"])

    def test_writing_a_whole_file(self):
        self.say("Look at the app")
        path, text = self.root / "notes.txt", "".join(f"line {i}\n" for i in range(20))
        self.assertEqual(self.act(tool="Write", file_path=str(path), content=text + "more\n").action, "pass")
        self.assertEqual(self.act(tool="Write", file_path=str(path), content="all new\n").action, "deny")
        self.assertEqual(self.act(tool="Write", file_path=str(self.root / "docs/a.md"), content="all new\n").action, "pass")

    def test_a_script_by_claude(self):
        script = self.root / "tidy.py"
        self.say("Show me the totals")
        self.act(tool="Write", file_path=str(script), content="x", runs=False)
        script.write_text("import sqlite3\nsqlite3.connect('data/shop.db').execute('DELETE FROM orders')\n", encoding="utf-8")
        event = {"session_id": "s", "cwd": str(self.root), "tool_name": "Write", "tool_input": {"file_path": str(script)}, "tool_use_id": str(self.number), "hook_event_name": "PostToolUse"}
        log.record(event, None, session.note(event, session.load(event)))
        self.assertEqual(self.act("python tidy.py").action, "deny")
        script.unlink()


if __name__ == "__main__":
    unittest.main()
