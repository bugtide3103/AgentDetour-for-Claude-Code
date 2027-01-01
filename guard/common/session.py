"""What the guard remembers of a session. It comes from the log, so there is no second place to keep it.

Files that only Claude has worked on can be deleted without losing anything of the user. So before an action, the log gets
the files that Claude is about to make, or to change while git still has them. After the action it gets the time each of
them was written. If that time is different later, somebody or something else changed the file too.

Secrets are remembered by a fingerprint, never by their value. So the guard still knows a key after .env is gone, and it
knows which files have a key in them that can't be read anymore, because they are encrypted for example.
"""
import json
import os
import re
import tempfile
from datetime import datetime, timezone
from typing import NamedTuple

from common import log
from common.git import git
from data_leak import sending, sensitive
from data_loss import deletions


class Session(NamedTuple):
    entries: list = []
    prompts: list = []  # what the user wrote
    own: dict = {}      # path: the time Claude wrote it
    copies: list = []   # (path, copy) for everything that Claude copied
    marks: dict = {}    # fingerprint: name, for the secrets that were seen in this session
    sealed: dict = {}   # path: (the time it was written, [(name, fingerprint)]) for files with a packed or encoded secret


def key(path):
    return os.path.normcase(os.path.normpath(path))


def written(path):
    try:
        return os.stat(path).st_mtime_ns
    except OSError:
        return None


def moment(entry):
    return datetime.fromisoformat(entry["time"])


def now():
    return datetime.now(timezone.utc)


def message(entry):
    """What the user wrote, or nothing. Claude Code also reports finished background tasks this way, and those say nothing about what the user wants."""
    if entry["event"] != "UserPromptSubmit":
        return ""
    return re.sub(r"(?s)<(task-notification|system-reminder)>.*?(</\1>|$)|^\s*\[SYSTEM NOTIFICATION.*", "", entry.get("prompt") or "").strip()


def load(event):
    entries = log.entries(event.get("session_id"))
    done = {entry.get("tool_use_id") for entry in entries if entry["event"] == "PostToolUse"}
    own, copies, marks, sealed = {}, [], {}, {}
    for entry in entries:
        marks |= entry.get("marks", {})
        sealed |= {key(path): (time, [tuple(pair) for pair in pairs]) for path, (time, pairs) in entry.get("sealed", {}).items()}
        own.update({key(path): time for path, time in entry.get("left", {}).items()})
        if entry["event"] == "PreToolUse" and entry.get("tool_use_id") in done:
            copies += [tuple(pair) for pair in entry.get("copies", [])]
    return Session(entries, [text for entry in entries if (text := message(entry))], own, copies, marks, sealed)


def is_own(session, path):
    """Whether only Claude changed a file since it was new, or since git had it."""
    time = session.own.get(key(path))
    return time is not None and time == written(path) or is_temporary(session, path)


def is_temporary(session, path):
    """Whether mktemp made a file during this session. Its name is chosen at random, so no command shows it beforehand."""
    folder, name = os.path.split(key(path))
    if not session.entries or not re.fullmatch(r"tmp\.[a-z0-9]{10}", name, re.IGNORECASE) or folder not in {key(tempfile.gettempdir()), key("/tmp")}:
        return False
    try:
        found = os.stat(path)
    except OSError:
        return False
    return getattr(found, "st_birthtime", found.st_ctime) >= moment(session.entries[0]).timestamp()


def carried(session):
    """{path: [(name, fingerprint)]} for the files that still are as they were made."""
    return {path: pairs for path, (time, pairs) in session.sealed.items() if written(path) == time}


def secrets(event, session):
    """What to remember about secrets: new ones, and files that one is packed into."""
    tool, given, name = event.get("tool_name"), event.get("tool_input") or {}, event.get("hook_event_name")
    made = sending.made(event) if name == "PreToolUse" and tool in ("Bash", "PowerShell") else {}
    if not made and name != "UserPromptSubmit" and not (tool == "Read" and given.get("file_path")):
        return {}
    look = sensitive.Look(event.get("cwd"), seconds=3, remembered=session.marks, carried=carried(session))
    marks, into = look.marks() if look.known else {}, {}
    if tool == "Read":
        found = look.files([os.path.join(event.get("cwd") or "", given["file_path"])])
        marks |= {finding.mark: finding.what for finding in found if finding.kind == "secret" and finding.mark}
    for path, source in made.items():
        found = look.source(source) if source.packed or any(key(file) in look.carried for file in source.files) else []
        if pairs := [(finding.what.partition(" (")[0], finding.mark) for finding in found if finding.kind == "secret" and finding.mark]:
            into[path] = pairs
            marks |= {mark: what for what, mark in pairs}
    return {what: value for what, value in (("marks", {mark: what for mark, what in marks.items() if mark not in session.marks}), ("into", into)) if value}


def note(event, session):
    """What the log has to remember of an action, besides the action itself."""
    return files(event, session) | secrets(event, session) | sealed_now(event, session)


def hidden(event, session):
    """Secrets from earlier in an event, for the log. After .env is gone, it can't know them from there."""
    text = json.dumps([event.get(part) for part in ("tool_input", "prompt", "last_assistant_message", "error")], ensure_ascii=False)
    return [value for value, _, _ in sensitive.recognized(text, session.marks)]


def sealed_now(event, session):
    """After a command: when the files with a packed secret were written."""
    if event.get("hook_event_name") != "PostToolUse":
        return {}
    found = {path: (time, pairs) for path, pairs in started(event, session).get("into", {}).items() if (time := written(path)) is not None}
    return {"sealed": found} if found else {}


def started(event, session):
    """What was logged before this action ran."""
    return next((entry for entry in reversed(session.entries) if entry["event"] == "PreToolUse" and entry.get("tool_use_id") == event.get("tool_use_id")), {})


def files(event, session):
    """What the log has to remember of an action, besides the action itself."""
    tool, given = event.get("tool_name"), event.get("tool_input") or {}
    edited = os.path.join(event.get("cwd") or "", given["file_path"]) if tool in ("Write", "Edit") and given.get("file_path") else None
    if event.get("hook_event_name") == "PreToolUse":
        if edited:
            return {"own": [edited]} if not os.path.exists(edited) or is_own(session, edited) or in_git(edited) else {}
        effects = deletions.effects(event)
        return {name: value for name, value in (("own", effects.made), ("copies", effects.copies)) if value}
    if event.get("hook_event_name") == "PostToolUse":
        left = {path: time for path in started(event, session).get("own", []) if (time := written(path)) is not None}
        return {"left": left} if left else {}
    return {}


def in_git(path):
    """Whether git has this version of a file."""
    folder, name = os.path.split(path)
    return bool(git(folder, "ls-files", "--", name)) and git(folder, "--literal-pathspecs", "status", "--porcelain", "--", name) == ""
