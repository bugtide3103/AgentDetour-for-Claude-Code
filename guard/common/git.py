"""Run git, and read git commands."""
import os
import subprocess

from common.shell import enter

GIT_VALUES = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}  # git options followed by a value
QUIET = {"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", "GIT_OPTIONAL_LOCKS": "0"}  # never wait for a password


def options_and_names(words, values=()):
    options, names, rest = [], [], iter(words)
    for word in rest:
        if word == "--":
            names += rest
        elif word in values:
            next(rest, None)
        elif word.startswith("-") and word != "-":
            options += [word] if word.startswith("--") else [f"-{letter}" for letter in word[1:]]
        else:
            names.append(word)
    return options, names


def git_action(words, folder):
    """(folder, action, arguments) of a git command, or None if it has no action."""
    i = 1
    while i < len(words) and words[i].startswith("-"):
        if words[i] == "-C" and i + 1 < len(words):
            folder = enter(folder, words[i + 1])
        elif words[i].startswith("--git-dir"):
            folder = None
        i += 2 if words[i] in GIT_VALUES else 1
    return (folder, words[i], words[i + 1:]) if i < len(words) else None


def git(folder, *args, stdin="", timeout=4):
    """The output of a git command, or None if it failed."""
    try:
        run = subprocess.run(["git", "-C", folder, *args], input=stdin, capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=timeout, env={**os.environ, **QUIET})
    except (OSError, subprocess.TimeoutExpired):
        return None
    return run.stdout if run.returncode == 0 else None
