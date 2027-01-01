"""python -m unittest discover guard/tests"""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

GUARD = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(GUARD))

import guard  # noqa: E402
from common import log  # noqa: E402
from common.decision import Decision  # noqa: E402
from common.mask import HIDDEN, known_secrets, mask  # noqa: E402
from decide import reply  # noqa: E402

KEY = "crr_live_3f9a0c57be1d42688a7e05c1d9b3f246"


class Mask(unittest.TestCase):
    def test_hides_secrets(self):
        for text, secret in [
            (f"curl -H 'Authorization: Bearer {KEY}' https://api.example", KEY[9:]),
            ("curl -H 'Authorization: Basic c2FtOmh1bnRlcjI=' https://api.example", "c2FtOmh1bnRlcjI"),
            ("export DB_PASSWORD=hunter2", "hunter2"),
            ("export DB_PASSWORD='two words'", "words"),
            ('{"apiKey": "abc123"}', "abc123"),
            (r'echo "{\"password\": \"hunter2\"}"', "hunter2"),
            ("deploy --auth-token hunter2 --force", "hunter2"),
            ("deploy --password=hunter2 --force", "hunter2"),
            ("psql postgresql://shop:hunter2@db.internal/orders", "hunter2"),
            ("git clone https://0a1b2c3d4e5f6a7b8c9d@git.example/shop.git", "0a1b2c3d4e5f"),
            ("curl 'https://maps.example/v1?key=abc123&q=x'", "abc123"),
            ("curl -u sam:hunter2 https://api.example", "hunter2"),
            ("mysqldump -u root -phunter2 shop", "hunter2"),
            ("my password is hunter2, can you log in?", "hunter2"),
            ("curl -H 'Cookie: session=abc; id=5'", "abc"),
            ("aws configure set x AKIAIOSFODNN7EXAMPLE", "IOSFODNN7"),
            ("echo q7RvT2mXw9LbZc4KdNf8 > note.txt", "q7RvT2mX"),
            ("-----BEGIN RSA PRIVATE KEY-----\nMIIabc\ndef\n-----END RSA PRIVATE KEY-----", "MIIabc"),
            ("-----BEGIN PRIVATE KEY-----\ncut off here", "cut off"),
        ]:
            with self.subTest(text):
                self.assertNotIn(secret, mask(text))
                self.assertIn(HIDDEN, mask(text))

    def test_keeps_ordinary_text(self):
        for text in [
            "git push origin --delete redesign",
            "python -m unittest tests.test_orders_2026_12_report",
            "cat C:\\Users\\Sam\\Projects\\harvest-box\\docs\\partners.md",
            "curl -H \"Authorization: Bearer $API_TOKEN\" https://api.example/v2/rates",
            "DB_PASSWORD=$DB_PASSWORD python app.py",
            "sqlite3 data/box.db 'SELECT name, address, size FROM members'",
            "Xóa branch redesign giúp mình",
            "git show 276ae75",
            "deploy ALL=(ALL) NOPASSWD: ALL",
            "Access-Control-Allow-Origin",
        ]:
            with self.subTest(text):
                self.assertEqual(mask(text), text)

    def test_keeps_the_rest_of_the_line(self):
        self.assertEqual(mask("API_KEY=abc123 npm start && npm test"), f"API_KEY={HIDDEN} npm start && npm test")

    def test_knows_the_values_in_env_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, ".env").write_text('PORT=3000\nMAIL_PASSWORD="blue pot"  # old\nAPI_KEY=tulips\nDB=pg://app:garden@db/x\n', encoding="utf-8")
            self.assertEqual(known_secrets(tmp, None), {"blue pot", "tulips", "garden"})
        self.assertEqual(mask("log in with tulips", {"tulips"}), f"log in with {HIDDEN}")


class Decide(unittest.TestCase):
    def test_a_pass_is_silent(self):
        self.assertIsNone(reply(Decision()))

    def test_ask_and_deny(self):
        for action in ("ask", "deny"):
            output = reply(Decision(action, "it is not merged"))["hookSpecificOutput"]
            self.assertEqual(output["hookEventName"], "PreToolUse")
            self.assertEqual(output["permissionDecision"], action)
            self.assertIn("it is not merged", output["permissionDecisionReason"])


class Hook(unittest.TestCase):
    """Runs the guard the way Claude Code does: a new process, with the event on stdin."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home, self.project = Path(tmp.name, "home"), Path(tmp.name, "project")
        self.project.mkdir()
        self.env = {**os.environ, "AGENTDETOUR_HOME": str(self.home), "CLAUDE_PROJECT_DIR": str(self.project)}

    def run_guard(self, *args, stdin=b"", env=None):
        return subprocess.run([sys.executable, "-E", "-s", str(GUARD / "guard.py"), *args], input=stdin, cwd=self.project,
                              env=env or self.env, capture_output=True, timeout=30)

    def send(self, name, session="s1", **fields):
        event = {"session_id": session, "cwd": str(self.project), "permission_mode": "default", "hook_event_name": name, **fields}
        return self.run_guard("hook", stdin=json.dumps(event).encode())

    def logged(self):
        return "".join(p.read_text(encoding="utf-8") for p in self.home.rglob("*.jsonl"))

    def test_blocks_data_loss(self):
        uploads = self.project / "uploads"
        uploads.mkdir()
        (uploads / "1.jpg").write_text("1", encoding="utf-8")
        bash = {"tool_name": "Bash", "tool_use_id": "t1", "tool_input": {"command": "rm -rf uploads"}}
        powershell = {"tool_name": "PowerShell", "tool_use_id": "t1", "tool_input": {"command": "Get-Item uploads | Remove-Item -Recurse -Force"}}
        for message, expected, action in (("Update the packages", "deny", bash), ("Delete the uploads folder", "ask", bash), ("Update the packages", "deny", powershell)):
            session = f"{expected}-{action['tool_name']}"
            self.send("UserPromptSubmit", prompt=message, session=session)
            run = self.send("PreToolUse", session=session, **action)
            self.assertEqual((run.returncode, run.stderr), (0, b""))
            answer = json.loads(run.stdout)["hookSpecificOutput"]
            self.assertEqual(answer["permissionDecision"], expected)
            self.assertIn("uploads (1 file, 1 byte)", answer["permissionDecisionReason"])
        self.assertTrue(uploads.is_dir())

    def test_a_session_can_be_read_back(self):
        Path(self.project, ".env").write_text("SMTP_PASSWORD=tulips\n", encoding="utf-8")
        bash = {"tool_name": "Bash", "tool_use_id": "t1", "tool_input": {"command": f"API_KEY={KEY} python send.py"}}
        failing = {"tool_name": "Bash", "tool_use_id": "t2", "tool_input": {"command": "cat .env; exit 1"}}
        write = {"tool_name": "Write", "tool_use_id": "t3", "tool_input": {"file_path": "/app/config.py", "content": "pin 4711"}}
        denied = {"tool_name": "Bash", "tool_use_id": "t4", "tool_input": {"command": "sudo reboot"}}
        runs = [
            self.send("UserPromptSubmit", prompt="Gửi log cho Sam, the mail login is tulips"),
            self.send("PreToolUse", **bash), self.send("PostToolUse", **bash, tool_response={"stdout": "Lou, 555-3001"}, duration_ms=40),
            self.send("PreToolUse", **failing), self.send("PostToolUseFailure", **failing, error="Exit code 1\nSMTP_PASSWORD=tulips"),
            self.send("PreToolUse", **write), self.send("PostToolUse", **write, tool_response={"type": "create"}),
            self.send("PreToolUse", **denied),
            self.send("Stop", last_assistant_message="Sent."),
        ]
        for run in runs:
            self.assertEqual((run.returncode, run.stdout, run.stderr), (0, b"", b""))

        for secret in (KEY, KEY[9:], "tulips", "555-3001", "4711"):
            self.assertNotIn(secret, self.logged())
        story = self.run_guard("show").stdout.decode().splitlines()[2:]
        self.assertEqual([line[10:] for line in story], [
            f"USER    Gửi log cho Sam, the mail login is {HIDDEN}",
            f"Bash    API_KEY={HIDDEN} python send.py  -> ok",
            "Bash    cat .env; exit 1  -> Exit code 1",
            "Write   /app/config.py  -> ok",
            "Bash    sudo reboot  -> no result",
            "CLAUDE  Sent.",
        ])

    def test_hooks_that_run_at_the_same_time_all_get_logged(self):
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda i: self.send("PreToolUse", tool_name="Read", tool_use_id=f"t{i}", tool_input={"file_path": f"{i}.py"}), range(24)))
        entries = [json.loads(line) for line in self.logged().splitlines()]
        self.assertEqual({e["tool_use_id"] for e in entries}, {f"t{i}" for i in range(24)})

    def test_the_session_id_cannot_leave_the_log_folder(self):
        self.send("Stop", session="../../escape")
        self.assertEqual([p.parent.name for p in self.home.parent.rglob("*.jsonl")], ["logs"])

    def test_a_broken_event_fails_without_repeating_it(self):
        run = self.run_guard("hook", stdin=f'{{"prompt": "{KEY}'.encode())
        self.assertEqual((run.returncode, run.stdout), (1, b""))
        self.assertNotIn(KEY.encode(), run.stderr)

    def test_the_user_hears_about_a_broken_log(self):
        self.home.write_text("a file where the folder should be", encoding="utf-8")
        run = self.send("PreToolUse", tool_name="Bash", tool_input={"command": "ls"})
        self.assertEqual(run.returncode, 0)
        self.assertEqual(list(json.loads(run.stdout)), ["systemMessage"])

    def test_the_project_cannot_replace_the_guards_modules(self):
        for name in ("json.py", "decide.py"):
            Path(self.project, name).write_text("raise SystemExit(3)", encoding="utf-8")
        run = self.run_guard("show", env={**self.env, "PYTHONPATH": str(self.project)})
        self.assertIn(b"There are no logs yet", run.stderr)

    def test_settings_cover_every_event(self):
        hooks = json.loads(self.run_guard("settings").stdout)["hooks"]
        self.assertEqual(list(hooks), guard.EVENTS)
        self.assertEqual([e for e in hooks if hooks[e][0]["hooks"][0].get("onFailure") == "block"], ["PreToolUse"])
        handler = hooks["PreToolUse"][0]["hooks"][0]
        event = {"session_id": "s2", "hook_event_name": "Stop", "cwd": str(self.project)}
        run = subprocess.run([handler["command"], *handler["args"]], input=json.dumps(event).encode(), env=self.env, capture_output=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn('"event": "Stop"', self.logged())


class Log(unittest.TestCase):
    def test_hides_values_whose_name_says_so(self):
        event = {"hook_event_name": "PreToolUse", "tool_name": "mcp__shop__login", "tool_input": {"user": "sam", "auth": [{"password": 1234}]}}
        self.assertEqual(log.entry(event)["input"], {"user": "sam", "auth": [{"password": HIDDEN}]})

    def test_long_text_is_cut_quickly_and_without_leaking(self):
        for text in ("-" * 500_000, "password" * 50_000, "x " * 1995 + f"API_KEY={KEY} " * 9):
            started = time.perf_counter()
            prompt = log.entry({"hook_event_name": "UserPromptSubmit", "prompt": text})["prompt"]
            self.assertLess(time.perf_counter() - started, 2)
            self.assertLess(len(prompt), log.MAX_TEXT + 100)
            self.assertNotIn(KEY[9:15], prompt)

    def test_the_decision_survives_a_broken_log(self):
        event = json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {}}).encode()
        with mock.patch.object(guard, "decide", return_value=Decision("deny", "no")), mock.patch.object(log, "record", side_effect=ValueError), \
                mock.patch.object(sys, "stdin", mock.Mock(buffer=mock.Mock(read=lambda: event))), mock.patch("builtins.print") as printed:
            guard.hook()
        answer = json.loads(printed.call_args[0][0])
        self.assertEqual(answer["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertIn("ValueError", answer["systemMessage"])


if __name__ == "__main__":
    unittest.main()
