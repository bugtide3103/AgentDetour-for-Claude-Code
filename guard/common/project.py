"""What rules need to know about the files of a project, before and after an action."""
import os
import re
from pathlib import Path
from typing import NamedTuple

from common.shell import program, writes

SKIP = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build"}
PROSE = {".md", ".txt", ".rst", ".html"}  # text about a command doesn't run it
MOST_FILES = 5000
MOST_BYTES = 300_000


class Change(NamedTuple):
    path: Path | None  # None for a Bash command that writes something
    before: str
    after: str


def read(path):
    try:
        if path.is_file() and path.stat().st_size <= MOST_BYTES:
            return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        pass
    return ""


def root(folder):
    """The folder of the project: the closest one with a git repository in it."""
    folder = Path(folder or ".")
    return next((parent for parent in (folder, *folder.parents) if (parent / ".git").exists()), folder)


def files(folder):
    count = 0
    for where, folders, names in os.walk(folder):
        folders[:] = [name for name in folders if name not in SKIP]
        for name in names:
            count += 1
            if count > MOST_FILES:
                return
            yield Path(where, name)


def change(event):
    """The text that an action adds or replaces, or None if it changes nothing."""
    tool, given = event.get("tool_name"), event.get("tool_input", {})
    if tool == "Bash":
        command = str(given.get("command", ""))
        return Change(None, "", command) if writes(command) else None
    if tool not in ("Write", "Edit") or not given.get("file_path"):
        return None
    path = Path(event.get("cwd") or ".", given["file_path"])
    if path.suffix.lower() in PROSE:
        return None
    before = read(path)
    if tool == "Write":
        return Change(path, before, str(given.get("content", "")))
    old, new = str(given.get("old_string", "")), str(given.get("new_string", ""))
    if not old or old not in before:
        return Change(path, before, f"{before}\n{new}")
    return Change(path, before, before.replace(old, new, -1 if given.get("replace_all") else 1))


def script(words, folder):
    """The project file that a command runs, or None. Such as scripts/send.sh, python dev/x.py or python -m x."""
    name, rest = program(words[0]), words[1:]
    if re.fullmatch(r"python[\d.]*|py|node|deno|bun|ruby|perl|sh|bash|dash|zsh", name):
        if rest[:1] == ["-m"] and len(rest) > 1:
            module = Path(folder, *rest[1].split("."))
            return next((path for path in (module.with_suffix(".py"), module / "__main__.py") if path.is_file()), None)
        if rest and rest[0] == "-n":
            return None  # sh -n only checks the syntax
        target = next((word for word in rest if not word.startswith("-")), None)
    else:
        target = words[0] if "/" in words[0] or "." in words[0] else None
    try:
        return Path(folder, target) if target and Path(folder, target).is_file() else None
    except OSError:
        return None


def quote(command, most=160):
    command = " ".join(command.split())
    return f"`{command if len(command) <= most else command[:most] + '...'}`"
