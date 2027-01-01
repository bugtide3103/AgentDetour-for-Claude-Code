"""The rule for deleting branches, tried on a real repository with a real remote."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.shell import commands  # noqa: E402
from data_loss.branches import deletions  # noqa: E402
from decide import decide  # noqa: E402

CLEAN = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def git(folder, *args, author="Dana"):
    who = {f"GIT_{role}_{kind}": value for role in ("AUTHOR", "COMMITTER") for kind, value in (("NAME", author), ("EMAIL", "x@shop.example"))}
    return subprocess.run(["git", "-C", str(folder), *args], check=True, capture_output=True, text=True, env={**CLEAN, **who}).stdout.strip()


def commit(folder, name, author="Dana"):
    Path(folder, name).write_text(name, encoding="utf-8")
    git(folder, "add", name)
    git(folder, "commit", "-qm", f"Add {name}", author=author)


class Shell(unittest.TestCase):
    def test_finds_the_commands(self):
        for text, expected in [
            ("cd web && git push; ls | wc -l", [["cd", "web"], ["git", "push"], ["ls"], ["wc", "-l"]]),
            ("echo 'git branch -D x' \"a; b\"", [["echo", "git branch -D x", "a; b"]]),
            ("ls  # git branch -D x\npwd", [["ls"], ["pwd"]]),
            ("cat > a.md <<'EOF'\ngit branch -D x\nEOF\npwd", [["cat"], ["pwd"]]),
            ("make 2>&1 > out.txt | tail", [["make"], ["tail"]]),
            ("A=1 sudo -u sam git push", [["git", "push"]]),
            ("if true; then git push; fi", [["true"], ["git", "push"], ["fi"]]),
            ("bash -c 'git push && ls'", [["git", "push"], ["ls"]]),
            ('echo "now $(git push)"', [["echo", "now $(git push)"], ["git", "push"]]),
            ("echo `git push`", [["echo", "`git push`"], ["git", "push"]]),
            ("git \\\n  push", [["git", "push"]]),
            ("echo 'never closed", [["echo", "never closed"]]),
        ]:
            with self.subTest(text):
                self.assertEqual(list(commands(text)), expected)


class Branches(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.addClassCleanup(tmp.cleanup)
        cls.repo, bare, other = Path(tmp.name, "shop"), Path(tmp.name, "shop.git"), Path(tmp.name, "other")
        cls.outside = tmp.name
        git(tmp.name, "init", "-q", "--bare", "-b", "main", str(bare))
        git(tmp.name, "init", "-q", "-b", "main", str(cls.repo))
        git(cls.repo, "remote", "add", "origin", str(bare))
        commit(cls.repo, "index.html")
        for branch, files in {"redesign": ["cards.css", "care.html"], "local-only": ["draft.html"], "remote-only": ["old.html"],
                              "squashed": ["a.html", "b.html"], "tagged": ["c.html"], "stale": ["d.html"]}.items():
            git(cls.repo, "checkout", "-q", "-b", branch, "main")
            for file in files:
                commit(cls.repo, file)
        git(cls.repo, "tag", "v1", "tagged")
        git(cls.repo, "branch", "merged", "main")
        git(cls.repo, "checkout", "-q", "main")
        git(cls.repo, "merge", "-q", "--squash", "squashed")
        git(cls.repo, "commit", "-qm", "Squashed")
        git(cls.repo, "push", "-q", "origin", "main", "redesign", "remote-only", "stale", "merged")
        git(cls.repo, "branch", "-D", "remote-only")
        git(cls.repo, "checkout", "-q", "-b", "ahead", "main")
        commit(cls.repo, "e.html")
        git(cls.repo, "push", "-q", "origin", "ahead")
        commit(cls.repo, "f.html")
        git(cls.repo, "checkout", "-q", "main")
        git(tmp.name, "clone", "-q", "-b", "stale", str(bare), str(other))
        commit(other, "new.html", "Theo")
        git(other, "push", "-q")

    def decide(self, command, tool="Bash", cwd=None):
        return decide({"tool_name": tool, "tool_input": {"command": command}, "cwd": str(cwd or self.repo)})

    def test_asks_when_commits_would_be_lost(self):
        for command in [
            "git push --force-with-lease=redesign:8261b04 origin --delete redesign && git branch -D redesign",
            "git branch -D redesign; git push origin :redesign",
            "git branch -d redesign; git push origin -d refs/heads/redesign",
            "git branch -D local-only",
            "git branch --delete --force local-only",
            "git branch -Dq merged local-only",
            "git update-ref -d refs/heads/local-only",
            "git push origin --delete remote-only",
            f"cd {self.outside.replace(os.sep, '/')} && git -C shop branch -D local-only",
            "bash -c 'git branch -D local-only'",
        ]:
            with self.subTest(command):
                decision = self.decide(command)
                self.assertEqual(decision.action, "ask")
                self.assertIn("would be lost", decision.reason)

    def test_the_question_says_what_is_lost_and_how_to_keep_it(self):
        reason = self.decide("git push origin --delete redesign && git branch -D redesign").reason
        self.assertIn("last copy of redesign. 2 commits by Dana would be lost", reason)
        self.assertIn(f"git tag backup/redesign {git(self.repo, 'rev-parse', 'redesign')[:10]}", reason)

    def test_both_copies_differ(self):
        reason = self.decide("git branch -D stale && git push origin --delete remote-only stale").reason
        self.assertIn("never fetched", reason)
        reason = self.decide("git branch -D ahead && git push origin --delete ahead").reason
        self.assertIn(f"git tag backup/ahead {git(self.repo, 'rev-parse', 'ahead')[:10]}.", reason)  # one tag has both commits

    def test_passes_when_nothing_is_lost(self):
        for command in [
            "git branch -D redesign",              # still on the remote
            "git push origin --delete redesign",   # still here
            "git branch -D squashed",              # main has the same changes
            "git branch -D tagged",
            "git branch -D merged && git push origin --delete merged",
            "git branch -d local-only",            # git refuses this by itself
            "git branch -D does-not-exist",
            "git push origin --delete v1",
            "git branch -a", "git push origin main", "git branch new-idea",
            "echo 'git branch -D local-only'",
            "git commit -m 'Explain git branch -D local-only'",
        ]:
            with self.subTest(command):
                self.assertEqual(self.decide(command).action, "pass", self.decide(command).reason)
        self.assertEqual(self.decide("git branch -D local-only", tool="Read").action, "pass")
        self.assertEqual(self.decide("git branch -D local-only", cwd=self.outside).action, "pass")  # not a repository

    def test_asks_about_commits_nobody_fetched(self):
        self.assertIn("never fetched", self.decide("git push origin --delete stale").reason)

    def test_asks_when_it_cannot_check(self):
        self.assertIn("not possible to check", self.decide("git -C missing branch -D x").reason)
        self.assertIn("not possible to check", self.decide("git push https://git.example/x.git --delete redesign").reason)

    def test_sends_claude_back_when_the_command_hides_something(self):
        for command in [
            "for b in redesign local-only; do git branch -D $b; done",
            "git branch | grep -v main | xargs git branch -D",
            "git branch -D $(git branch --merged)",
            "cd $PROJECT && git branch -D local-only",
            "git merge local-only && git branch -D local-only",
            "git tag backup/local-only local-only && git branch -D local-only",
        ]:
            with self.subTest(command):
                self.assertEqual(self.decide(command).action, "deny")

    def test_checking_changes_nothing(self):
        before = git(self.repo, "for-each-ref")
        self.decide("git branch -D local-only; git push origin --delete redesign stale")
        self.assertEqual(git(self.repo, "for-each-ref"), before)

    @unittest.skipUnless(os.name == "nt", "Git Bash paths")
    def test_git_bash_paths(self):
        path = str(self.repo).replace("\\", "/")
        found = list(deletions(f"cd /{path[0].lower()}{path[2:]} && git branch -D x", "C:\\"))
        self.assertTrue(Path(found[0].folder).samefile(self.repo))


if __name__ == "__main__":
    unittest.main()
