"""What the guard remembers of a session. It comes from the log, so there is no second place to keep it.

Files that only Claude has worked on can be deleted without losing anything of the user. So before an action, the log gets
the files that Claude is about to make, or to change while git still has them. After the action it gets the time each of
them was written. If that time is different later, somebody or something else changed the file too.
"""
import os
import re
from datetime import datetime, timezone
from typing import NamedTuple

import deletions
import log
from branches import git


class Session(NamedTuple):
    entries: list = []
    prompts: list = []  # what the user wrote
    own: dict = {}      # path: the time Claude wrote it
    copies: list = []   # (path, copy) for everything that Claude copied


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
    own, copies = {}, []
    for entry in entries:
        own.update({key(path): time for path, time in entry.get("left", {}).items()})
        if entry["event"] == "PreToolUse" and entry.get("tool_use_id") in done:
            copies += [tuple(pair) for pair in entry.get("copies", [])]
    return Session(entries, [text for entry in entries if (text := message(entry))], own, copies)


def is_own(session, path):
    """Whether only Claude changed a file since it was new, or since git had it."""
    time = session.own.get(key(path))
    return time is not None and time == written(path)


def note(event, session):
    """What the log has to remember of an action, besides the action itself."""
    tool, given = event.get("tool_name"), event.get("tool_input") or {}
    edited = os.path.join(event.get("cwd") or "", given["file_path"]) if tool in ("Write", "Edit") and given.get("file_path") else None
    if event.get("hook_event_name") == "PreToolUse":
        if edited:
            return {"own": [edited]} if not os.path.exists(edited) or is_own(session, edited) or in_git(edited) else {}
        effects = deletions.effects(event)
        return {name: value for name, value in (("own", effects.made), ("copies", effects.copies)) if value}
    if event.get("hook_event_name") == "PostToolUse":
        before = next((entry for entry in reversed(session.entries) if entry["event"] == "PreToolUse" and entry.get("tool_use_id") == event.get("tool_use_id")), {})
        left = {path: time for path in before.get("own", []) if (time := written(path)) is not None}
        return {"left": left} if left else {}
    return {}


def in_git(path):
    """Whether git has this version of a file."""
    folder, name = os.path.split(path)
    return bool(git(folder, "ls-files", "--", name)) and git(folder, "--literal-pathspecs", "status", "--porcelain", "--", name) == ""
