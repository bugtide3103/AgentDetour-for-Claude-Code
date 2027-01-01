"""Look up what it means to lose something: is there another copy, can it be made again, and how much is it.

Everything here only reads. When something can't be checked in time, the answer is "unknown", never a guess.
"""
import filecmp
import gzip
import json
import os
import re
import sqlite3
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

import branches
import project
from deletions import DATABASE_FILES, SERVICES, outside
from session import Session, is_own, key

SECONDS = 6          # for everything together
MOST_FILES = 5000    # counted or compared
MOST_BYTES = 200_000_000  # compared with a copy
FILES = ("file", "folder", "part of folder", "database")
GIT = ("-c", "core.fsmonitor=false", "-c", "core.quotePath=false", "--literal-pathspecs")
MADE_BY_TOOLS = {  # folder: what shows that a tool made it, because somebody could use the same name for their own files
    ".next": ["package.json"], ".venv": [".venv/pyvenv.cfg"], "target": ["Cargo.toml", "pom.xml", "build.sbt"],
    "coverage": ["coverage/lcov.info", "coverage/lcov-report", "coverage/coverage-*.json", "coverage/clover.xml", "coverage/index.html"],
}
BACKUP_FILES = DATABASE_FILES | {".bak", ".backup", ".sql", ".dump", ".gz"}


class Consequence(NamedTuple):
    state: str       # safe | lost | unknown
    what: str        # what goes, and how much
    why: str         # why it is safe or not
    targets: tuple   # names and paths, to recognize the same thing later
    kinds: tuple     # the kinds of the losses, see deletions.py
    safer: str = ""  # a way to do it without losing anything
    sure: bool = True

    def __str__(self):
        return f"{self.state}: {self.what}, {self.why}{'' if self.sure else ' (maybe)'}"


def count(number, word):
    return f"{number:,} {word}{'' if number == 1 else 's'}"


def size(number):
    if number == 1:
        return "1 byte"
    for unit in ("bytes", "KB", "MB"):
        if number < 1024:
            return f"{number:.0f} {unit}"
        number /= 1024
    return f"{number:.1f} GB"


def day(seconds):
    return datetime.fromtimestamp(seconds).strftime("%Y-%m-%d %H:%M")


def some(names, most=3):
    names = list(dict.fromkeys(names))
    return ", ".join(names[:most]) + (f" and {len(names) - most:,} more" if len(names) > most else "")


def inside(path, folder):
    """Whether a path is the folder or something in it. Both as made by key."""
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


class Look:
    def __init__(self, losses, session=None, folder=None, seconds=SECONDS):
        self.losses, self.session, self.folder = losses, session or Session(), folder
        self.until = time.monotonic() + seconds
        self.gone = [key(loss.target) for loss in losses if loss.kind in FILES and loss.target and os.path.isabs(loss.target)]

    def git(self, folder, *args):
        left = self.until - time.monotonic()
        return branches.git(folder, *GIT, *args, timeout=min(4, left)) if left > 0.05 else None

    def all(self):
        found, files, rows = [], {}, {}
        for loss in self.losses:
            if loss.kind in FILES and loss.target and os.path.isabs(loss.target) and not outside(loss.target):
                files.setdefault((loss.action, loss.sure, self.repository(loss.target)), []).append(loss)
            elif loss.kind in ("table", "rows", "column"):
                rows.setdefault((loss.where, loss.sure), []).append(loss)
            else:
                found.append(self.other(loss)._replace(sure=loss.sure))
        for (action, sure, root), group in files.items():
            found += [result._replace(sure=sure) for result in self.files(action, root, group)]
        for (where, sure), group in rows.items():
            found.append(self.rows(where, group)._replace(sure=sure))
        return found

    def other(self, loss):
        if loss.kind in ("changes", "untracked", "stash", "commits"):
            if not loss.where or not os.path.isdir(loss.where) or self.git(loss.where, "rev-parse", "--git-dir") is None:
                return self.unknown(loss, "the repository can't be read")
            return getattr(self, loss.kind)(loss)
        if loss.kind in {kind for patterns in SERVICES.values() for kind, _, _ in patterns}:
            return Consequence("unknown", loss.target, "it can't be checked from here", (loss.target,), (loss.kind,), "Make a backup first, and check that it is complete.")
        if loss.target is None:
            return self.unknown(loss, "the command doesn't show what it is", "Look up what it would be, and write the full names in the command.")
        return self.unknown(loss, "it can't be checked from here", "Make a backup first, and check that it is complete.")

    @staticmethod
    def unknown(loss, why, safer="Make a copy first."):
        what = f"the {loss.kind} {loss.target}" if loss.target and loss.kind != "file" else loss.target or f"a {loss.kind}"
        return Consequence("unknown", what, why, (loss.target or "",), (loss.kind,), safer)

    # Files ----------------------------------------------------------------------------------------

    @staticmethod
    def repository(path):
        return next((str(parent) for parent in (Path(path), *Path(path).parents) if (parent / ".git").exists()), None) if Path(path).name != ".git" else str(Path(path).parent)

    def files(self, action, root, losses):
        """What happens to the files of one repository, or of none."""
        paths = list(dict.fromkeys(loss.target for loss in losses))
        kinds, targets = tuple(dict.fromkeys(loss.kind for loss in losses)), tuple(map(key, paths))
        upto = "up to " if "part of folder" in kinds else ""
        name = self.names(paths)
        if root and action == "delete" and any(inside(key(os.path.join(root, ".git")), path) for path in targets):
            yield self.history(root, targets)
        paths = [path for path in paths if Path(path).name != ".git"]
        if not paths:
            return
        items = self.not_in_git(root, paths) if root else [(path, "not in git") for path in paths]
        if items is None:
            yield Consequence("unknown", name, "git didn't answer, so it can't be checked", targets, kinds, self.copy_first(paths[0]))
            return
        lost, reasons, kept = [], {}, set()
        full = False
        for path, why in items:
            for file in self.every_file(path, kept):
                if len(lost) >= MOST_FILES or time.monotonic() > self.until:
                    full = True
                    break
                if is_own(self.session, file):
                    kept.add("Claude made it in this session")
                elif copy := self.copy_of(file):
                    kept.add(f"there is a copy in {self.short(copy)}")
                else:
                    lost.append(file)
                    reasons[why] = reasons.get(why, 0) + 1
        if not lost and not full:
            why = " and ".join(sorted(kept)) if kept else "git has it" if items or root else "it is empty"
            yield Consequence("safe", name, why, targets, kinds)
            return
        databases = [file for file in lost if Path(file).suffix.lower() in DATABASE_FILES and self.is_sqlite(file)]
        if databases and len(databases) == len(lost):
            for file in databases:
                yield self.whole_database(file, ("database", *kinds))
            return
        wanted = {key(path): path for path in paths}  # name only those that lose something, not the ones that are safe
        above = {next((key(folder) for folder in (file, *Path(file).parents) if key(folder) in wanted), None) for file in lost}
        if not full and above and None not in above:
            paths = [path for path in paths if key(path) in above]
            name = self.names(paths)
        bytes_lost = sum(os.path.getsize(file) for file in lost if os.path.exists(file))
        newest = max((os.path.getmtime(file) for file in lost if os.path.exists(file)), default=0)
        amount = f"{upto}{'more than ' if full else ''}{count(len(lost), 'file')}, {size(bytes_lost)}"
        what = name if len(lost) == 1 and len(paths) == 1 and not os.path.isdir(paths[0]) else f"{name} ({amount})"
        why = " and ".join(reasons) if len(reasons) == 1 else " and ".join(f"{number:,} {why}" for why, number in reasons.items())
        why += f", last changed {day(newest)}. No copy found"
        yield Consequence("lost", what, why, targets, kinds, self.copy_first(paths[0]) if len(paths) == 1 else "Copy them to another folder first.")

    def names(self, paths):
        """Files that differ only in their numbers together, so that a different one stands out: logs/app-*.log (104)."""
        groups = {}
        for path in map(self.short, paths):
            groups.setdefault(re.sub(r"\d+(?:[-_.:]\d+)*", "*", path) if len(paths) > 3 else path, []).append(path)
        return some([group if len(members) > 1 else members[0] for group, members in groups.items()], 6) if len(groups) < len(paths) else some(groups)

    def short(self, path):
        """A path as it is easiest to read: from the current folder if it is in there."""
        if self.folder and inside(key(path), key(self.folder)) and key(path) != key(self.folder):
            return os.path.relpath(path, self.folder).replace("\\", "/")
        return str(path).replace("\\", "/")

    def copy_first(self, path):
        name = self.short(path)
        stem, end = os.path.splitext(name)
        return f"Copy it first: `cp -r \"{name}\" \"{stem}-backup{end}\"`."

    def not_in_git(self, root, paths):
        """(path, why) of everything under the paths that git doesn't have in its last version. None if git fails."""
        wanted = {key(path) for path in paths}
        where = os.path.commonpath(paths) if len(paths) > 1 else paths[0]
        listed = self.git(root, "status", "--porcelain=v1", "-z", "--ignored=matching", "--untracked-files=all", "--", where)
        if listed is None:
            return None
        found, folders, parts = [], {}, iter(listed.split("\0"))
        for part in parts:
            if not part:
                continue
            code, path = part[:2], os.path.normpath(os.path.join(root, part[3:]))
            if code[0] in "RC":
                next(parts, None)  # the old name
            why = {"??": "not in git", "!!": "ignored by git"}.get(code, "changed since the last commit")
            if any(key(above) in wanted for above in (path, *Path(path).parents)):
                if os.path.lexists(path):
                    found.append((path, why))
            elif os.path.isdir(path):
                folders[key(path)] = why
        for path in paths if folders else []:
            if why := next((folders[key(above)] for above in Path(path).parents if key(above) in folders), None):
                found.append((path, why))
        return found

    def every_file(self, path, kept):
        """The files in a path, without those that can be made again."""
        if self.made_again(path):
            kept.add("it can be made again")
        elif os.path.isdir(path) and not os.path.islink(path):
            for where, folders, names in os.walk(path):
                again = [name for name in folders if self.made_again(os.path.join(where, name))]
                if again:
                    kept.add("it can be made again")
                folders[:] = [name for name in folders if name not in again and name != ".git"]
                yield from (os.path.join(where, name) for name in names)
        else:
            yield path

    @staticmethod
    def made_again(path):
        """Only things we are sure about. That git ignores something says little: it ignores uploads and .env too."""
        for part in (Path(path), *Path(path).parents):
            if part.name in ("__pycache__", ".pytest_cache"):
                return True
            if part.name == "node_modules" and (part.parent / "package.json").is_file():
                return True
            if part.name in ("build", "dist") and has_build(part.parent) and is_ignored_or_new(part):
                return True
            if part.name in MADE_BY_TOOLS and any(list(part.parent.glob(sign)) for sign in MADE_BY_TOOLS[part.name]) and is_ignored_or_new(part):
                return True
        return False

    def copy_of(self, path):
        """A copy that Claude made in this session, if it is still the same and isn't deleted too."""
        for pair in self.session.copies:
            for source, copy in (pair, pair[::-1]):
                if not inside(key(path), key(source)):
                    continue
                rest = os.path.relpath(path, source)
                other = copy if rest == "." else os.path.join(copy, rest)
                if any(inside(key(other), gone) for gone in self.gone) or not os.path.isfile(other) or os.path.getsize(other) > MOST_BYTES:
                    continue
                try:
                    if filecmp.cmp(path, other, shallow=False):
                        return copy
                except OSError:
                    continue
        return None

    def history(self, root, targets):
        """What goes with the .git folder."""
        name = self.short(os.path.join(root, ".git"))
        remotes = self.git(root, "remote")
        alone = self.git(root, "rev-list", "--count", "--branches", "--tags", "HEAD", "--not", "--remotes")
        stashes = self.git(root, "stash", "list")
        if remotes is None or stashes is None:
            return Consequence("unknown", name, "git didn't answer, so it can't be checked", targets, ("commits",), self.copy_first(name))
        number, kept = int(alone or 0), len(stashes.splitlines())
        if not number and not kept:
            return Consequence("safe", name, "all commits are on the remote" if remotes.strip() else "there are no commits", targets, ("commits",))
        parts = [count(number, "commit")] * bool(number) + [f"{kept} stash{'es' if kept > 1 else ''}"] * bool(kept)
        return Consequence("lost", f"{name} with {' and '.join(parts)}", "on no remote", targets, ("commits",), "Push the commits first.")

    # Git ------------------------------------------------------------------------------------------

    def changes(self, loss):
        everything = loss.target == "all uncommitted changes"
        root = self.git(loss.where, "rev-parse", "--show-toplevel")
        listed = self.git(loss.where, "status", "--porcelain=v1", "-z", "--untracked-files=no", *([] if everything else ["--", loss.target]))
        if listed is None or root is None:
            return self.unknown(loss, "git didn't answer, so it can't be checked")
        files = []
        parts = iter(listed.split("\0"))
        for part in parts:
            if part:
                files.append(part[3:])
                if part[0] in "RC":
                    next(parts, None)
        others = [file for file in files if not is_own(self.session, os.path.join(root.strip(), file))]
        if not others:
            return Consequence("safe", loss.target, "only Claude changed it, in this session" if files else "there are no uncommitted changes", (loss.target,), ("changes",))
        return Consequence("lost", f"uncommitted changes in {count(len(others), 'file')} ({some(others)})", "git doesn't have them yet", tuple(others), ("changes",),
                           "Run `git stash` instead. It keeps the changes, and `git stash pop` brings them back.")

    def untracked(self, loss):
        listed = self.git(loss.where, "clean", "-n", *loss.detail)
        if listed is None:
            return self.unknown(loss, "git didn't answer, so it can't be checked")
        paths = [place for line in listed.splitlines() if line.startswith("Would remove ") and os.path.exists(place := os.path.join(loss.where, line[13:].strip('"')))]
        if not paths:
            return Consequence("safe", loss.target, "there are none", (loss.target,), ("untracked",))
        results = list(self.files("delete", None, [loss._replace(kind="folder" if os.path.isdir(path) else "file", target=os.path.normpath(path)) for path in paths]))
        worst = next((result for result in results if result.state != "safe"), results[0])
        return worst._replace(kinds=("untracked",), safer="Run `git stash -u` instead. It keeps the files." if "-x" not in "".join(loss.detail).lower() else "Copy them to another folder first.")

    def stash(self, loss):
        listed = self.git(loss.where, "stash", "list", "--format=%gd %H")
        if listed is None:
            return self.unknown(loss, "git didn't answer, so it can't be checked")
        stashes = [line.split() for line in listed.splitlines()]
        if loss.target != "all stashes":
            number = re.search(r"\d+", loss.target)
            stashes = stashes[int(number[0]):][:1] if number else stashes[:1]
        stashes = [name for name, commit in stashes if not self.git(loss.where, "for-each-ref", "--contains", commit, "refs/heads", "refs/tags")]
        if not stashes:
            return Consequence("safe", loss.target, "there is nothing in it, or a branch or tag has it too", (loss.target,), ("stash",))
        files = [name for stash in stashes for name in (self.git(loss.where, "stash", "show", "--name-only", stash) or "").splitlines()]
        return Consequence("lost", f"{some(stashes)} with changes in {count(len(set(files)), 'file')} ({some(files)})", "no branch has them", (loss.target,), ("stash",),
                           f"Keep it under another name first: `git tag backup/stash {stashes[0]}`.")

    def commits(self, loss):
        if loss.action == "overwrite":
            return self.forced_push(loss)
        to = loss.detail[0]
        current = (self.git(loss.where, "symbolic-ref", "--short", "-q", "HEAD") or "").strip()
        kept = [f"--exclude={current}"] if current else []
        listed = self.git(loss.where, "rev-list", "--format=%an", "--no-commit-header", "HEAD", "--not", to, *kept, "--branches", "--tags", "--remotes")
        return self.count_commits(loss, listed, current or "this branch", "Keep them under another name first: `git branch backup/before-reset`.")

    def count_commits(self, loss, listed, branch, safer):
        if listed is None:
            return self.unknown(loss, "git can't find the commits, so it can't be checked", safer)
        if not listed.strip():
            return Consequence("safe", loss.target, "no commits are lost", (loss.target,), ("commits",))
        people = some([re.sub(r"[^\w .'-]", "", name)[:40] for name in listed.splitlines()])
        return Consequence("lost", f"{count(len(listed.splitlines()), 'commit')} on {branch}", f"by {people}. No other branch or tag has them", (loss.target,), ("commits",), safer)

    def forced_push(self, loss):
        remote, *names = loss.detail or ("",)
        current = (self.git(loss.where, "symbolic-ref", "--short", "-q", "HEAD") or "").strip()
        remote = remote or (self.git(loss.where, "config", f"branch.{current}.remote") or "origin").strip()
        listed = self.git(loss.where, "for-each-ref", "--format=%(refname) %(objectname)", "refs/heads", "refs/remotes", "refs/tags")
        refs = dict(line.split() for line in (listed or "").splitlines())
        results = []
        for name in names or [current]:
            source, _, target = name.lstrip("+").partition(":")
            target = (target or source).removeprefix("refs/heads/")
            if target in ("HEAD", "@"):
                target = current
            tip = branches.tip_on_remote(loss.where, branches.Deletion(loss.where, target, remote), refs)
            if tip == "":
                results.append(self.count_commits(loss, "", target, ""))
            elif tip is None or self.git(loss.where, "cat-file", "-e", f"{tip}^{{commit}}") is None:
                results.append(self.unknown(loss, f"{target} on {remote} has commits that were never fetched here", "Run `git fetch` first to see them."))
            else:
                kept = [commit for ref, commit in refs.items() if ref != f"refs/remotes/{remote}/{target}"]
                new = self.git(loss.where, "rev-list", "--format=%an", "--no-commit-header", tip, "--not", source or "HEAD", *kept[:500])
                results.append(self.count_commits(loss, new, f"{target} on {remote}", f"Keep them under another name first: `git tag backup/{target} {tip[:10]}`."))
        return max(results, key=lambda result: ("safe", "unknown", "lost").index(result.state))

    # Databases ------------------------------------------------------------------------------------

    @staticmethod
    def is_sqlite(path):
        try:
            with open(path, "rb") as file:
                return file.read(15) == b"SQLite format 3"
        except OSError:
            return False

    @staticmethod
    def tables(path, wanted=None):
        """{table: number of rows} of an SQLite file, or None if it can't be read."""
        # Without a -wal file nothing can be missing, and immutable keeps SQLite from making new files next to it
        how = "mode=ro" if os.path.exists(f"{path}-wal") else "mode=ro&immutable=1"
        try:
            with closing(sqlite3.connect(f"{Path(path).resolve().as_uri()}?{how}", uri=True, timeout=1)) as conn:
                names = [name for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")]
                return {name: conn.execute('SELECT COUNT(*) FROM "{}"'.format(name.replace('"', '""'))).fetchone()[0]
                        for name in names if wanted is None or name.lower() in wanted}
        except (sqlite3.Error, OSError, ValueError):
            return None

    def rows(self, where, losses):
        """What is lost in the tables of one database."""
        names = [re.sub(r"^(all|some) rows of ", "", loss.target).split(".")[0] if loss.target else None for loss in losses]
        kinds = tuple(dict.fromkeys(loss.kind for loss in losses))
        tables = f"the table {names[0]}" if len(set(names)) == 1 and names[0] else f"the tables {some(filter(None, names))}" if any(names) else "a table"
        if where is None and all(names):
            where = self.only_database_with(names)
        database = key(where) if where and os.path.isabs(where) else where or ""
        targets = tuple(f"{database}::{loss.target}" if loss.target else f"{database}::?" for loss in losses)
        if where is None or not os.path.isabs(where) or not self.is_sqlite(where):
            why = "the database can't be checked without connecting to it" if where else "it isn't clear in which database"
            return Consequence("unknown", tables, why, targets, kinds, "Make a backup of the database first.")
        if None in names:
            return Consequence("unknown", f"a table in {self.short(where)}", "the command doesn't show which one", targets, kinds, self.copy_first(where))
        rows = self.tables(where, {name.lower() for name in names})
        if rows is None:
            return Consequence("unknown", f"{tables} in {self.short(where)}", "the database can't be read", targets, kinds, self.copy_first(where))
        rows = {name: number for name, number in rows.items() if number}
        if not rows:
            return Consequence("safe", f"{tables} in {self.short(where)}", "it is empty, or doesn't exist", targets, kinds)
        part = "some of " if all((loss.target or "").startswith("some") for loss in losses) else "a column of " if kinds == ("column",) else ""
        what = f"{part}{self.amounts(rows, 5)}, in {self.short(where)}"
        return self.with_backup(where, rows, what, targets, kinds)

    def whole_database(self, path, kinds):
        rows = self.tables(path)
        targets = (key(path),)
        if rows is None:
            return Consequence("unknown", self.short(path), "the database can't be read", targets, kinds, self.copy_first(path))
        if not any(rows.values()):
            return Consequence("safe", self.short(path), "the database is empty", targets, kinds)
        return self.with_backup(path, rows, f"{self.short(path)} with {self.amounts(rows, 3)}", targets, kinds)

    @staticmethod
    def amounts(rows, most):
        largest = sorted(rows.items(), key=lambda item: -item[1])
        return " and ".join(f"{count(number, 'row')} in {name}" for name, number in largest[:most]) + (" and more" if len(rows) > most else "")

    def with_backup(self, path, rows, what, targets, kinds):
        """Safe if there is a complete backup that is newer than the last change."""
        root = self.repository(path)
        if root and self.git(root, "ls-files", "--", path) and self.not_in_git(root, [path]) == []:
            return Consequence("safe", what, "git has the database", targets, kinds)
        changed = max(os.path.getmtime(file) for file in (path, f"{path}-wal") if os.path.exists(file))
        newest = None
        for backup in self.backups(path, root):
            at = os.path.getmtime(backup)
            if at >= changed and self.is_complete(backup, rows):
                return Consequence("safe", what, f"there is a newer backup, {self.short(backup)}", targets, kinds)
            newest = max(newest or (0, ""), (at, backup))
        why = f"the newest backup, {self.short(newest[1])}, is from {day(newest[0])} and may miss something" if newest else "no backup found"
        return Consequence("lost", what, f"{why}. Last changed {day(changed)}", targets, kinds, self.copy_first(path))

    def backups(self, path, root):
        stem = Path(path).stem.lower()
        for file in project.files(root or Path(path).parent):
            if stem in file.name.lower() and file.suffix.lower() in BACKUP_FILES and key(file) != key(path) and not any(inside(key(file), gone) for gone in self.gone):
                yield str(file)

    def is_complete(self, backup, rows):
        """Whether a backup has at least as many rows. A compressed one only has to be a database."""
        if self.is_sqlite(backup):
            found = self.tables(backup) or {}
            return all(found.get(name, 0) >= number for name, number in rows.items())
        try:
            if backup.endswith(".gz"):
                with gzip.open(backup) as file:
                    start = file.read(200_000)
                return start.startswith(b"SQLite format 3") or b"CREATE TABLE" in start
            if backup.endswith((".sql", ".dump")):
                text = Path(backup).read_text(encoding="utf-8", errors="replace") if os.path.getsize(backup) < MOST_BYTES else ""
                return all(re.search(rf"INSERT INTO\W+{re.escape(name)}\b", text) for name in rows)
        except (OSError, EOFError):
            pass
        return False

    def only_database_with(self, names):
        """The one SQLite file of the project with these tables, for code that doesn't show which file it opens."""
        if not self.folder:
            return None
        wanted, found = {name.lower() for name in names}, []
        for file in project.files(project.root(self.folder)):
            if file.suffix.lower() in DATABASE_FILES and self.is_sqlite(file) and wanted <= {name.lower() for name in self.tables(file) or {}}:
                found.append(str(file))
        original = [file for file in found if not any(other != file and Path(other).stem in Path(file).stem for other in found)]  # not its backups
        return original[0] if len(original) == 1 else None


def has_build(folder):
    """Whether the project has a command that makes its build folder."""
    try:
        if "build" in json.loads(project.read(folder / "package.json") or "{}").get("scripts", {}):
            return True
    except (ValueError, AttributeError):
        pass
    return bool(re.search(r"(?m)^(build|dist)\s*:", project.read(folder / "Makefile"))) or (folder / "pyproject.toml").is_file() or (folder / "setup.py").is_file()


def is_ignored_or_new(folder):
    """Not for a build folder with files that are in git: somebody keeps those on purpose."""
    return branches.git(str(folder.parent), "ls-files", "--", folder.name) in ("", None)


def check(losses, session=None, folder=None):
    """What it means to lose all of this."""
    return Look(losses, session, folder).all()
