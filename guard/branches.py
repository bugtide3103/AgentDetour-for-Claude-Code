"""Rule: ask before deleting a branch when that loses commits.

Deleting a branch is fine as long as its commits are still on another branch or tag. So a local branch that was
pushed can go without a question, and the question comes when the last copy is about to be deleted.
"""
import os
import re
import subprocess
from pathlib import Path
from typing import NamedTuple

from decision import Decision
from shell import enter, is_unknown, program, steps

GIT_VALUES = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}  # git options followed by a value
PUSH_VALUES = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}
SAVES_WORK = {"merge", "pull", "rebase", "cherry-pick", "fetch", "tag"}  # after these, less may be lost than we can see now
QUIET = {"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", "GIT_OPTIONAL_LOCKS": "0"}  # never wait for a password


class Deletion(NamedTuple):
    folder: str | None         # None if the command doesn't show where it runs
    name: str
    remote: str | None = None  # None for a local branch
    forced: bool = True        # git branch -d refuses to delete unmerged work, -D does not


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


def git_commands(command, folder):
    """(folder, action, arguments) of every git command in a Bash command."""
    for folder, words in steps(command, folder):
        if program(words[0]) == "git" and (found := git_action(words, folder)):
            yield found


def deletions(command, folder):
    """Every branch deletion in a Bash command."""
    for where, action, args in git_commands(command, folder):
        if action == "branch":
            options, names = options_and_names(args)
            if {"-r", "--remotes"} & set(options) or not {"-d", "-D", "--delete"} & set(options):
                continue  # -r only forgets what the remote looked like
            forced = bool({"-D", "-f", "--force"} & set(options))
            yield from (Deletion(where, name, None, forced) for name in names)
        elif action == "push":
            options, names = options_and_names(args, PUSH_VALUES)
            remote, names = (names[0], names[1:]) if names else ("", [])
            if not {"-d", "--delete"} & set(options):
                names = [name.lstrip("+")[1:] for name in names if re.match(r"\+?:.", name)]
            yield from (Deletion(where, name.removeprefix("refs/heads/"), remote) for name in names if not name.startswith("refs/tags/"))
        elif action == "update-ref" and "-d" in args:
            yield from (Deletion(where, name.removeprefix("refs/heads/")) for name in args if name.startswith("refs/heads/"))


def git(folder, *args, stdin="", timeout=4):
    """The output of a git command, or None if it failed."""
    try:
        run = subprocess.run(["git", "-C", folder, *args], input=stdin, capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=timeout, env={**os.environ, **QUIET})
    except (OSError, subprocess.TimeoutExpired):
        return None
    return run.stdout if run.returncode == 0 else None


def tip_on_remote(folder, deletion, refs):
    """The commit a remote branch points to, "" if there is no such branch, or None if we can't tell."""
    name = f"refs/heads/{deletion.name}"
    if deletion.remote in (git(folder, "remote") or "").splitlines():
        listed = git(folder, "ls-remote", deletion.remote, name)  # somebody may have pushed since the last fetch
        if listed is not None:
            return next((line.split()[0] for line in listed.splitlines() if line.endswith(f"\t{name}")), "")
    known = refs.get(f"refs/remotes/{deletion.remote}/{deletion.name}")
    return known or ("" if f"refs/tags/{deletion.name}" in refs else None)


def already_in_main(folder, tip, refs):
    """Whether main has all the changes, even if the commits differ, as after a squash merge."""
    for name in ("refs/remotes/origin/main", "refs/remotes/origin/master", "refs/heads/main", "refs/heads/master"):
        if name in refs:
            merged = git(folder, "merge-tree", "--write-tree", refs[name], tip)
            if merged and merged.strip() == (git(folder, "rev-parse", f"{refs[name]}^{{tree}}") or "").strip():
                return True
    return False


def contains(folder, commit, older):
    return git(folder, "merge-base", "--is-ancestor", older, commit) is not None


def check_folder(folder, group):
    """The decision for all deletions in one repository."""
    names = " and ".join(dict.fromkeys(d.name for d in group))
    cannot_tell = Decision("ask", f"This deletes the branch {names}, and it was not possible to check whether that loses commits. "
                                  "This only goes ahead with a yes from the user.")
    if not Path(folder).is_dir():
        return cannot_tell
    listed = git(folder, "for-each-ref", "--format=%(refname) %(objectname) %(symref)", "refs/heads", "refs/remotes", "refs/tags")
    if listed is None:
        return cannot_tell if git(folder, "rev-parse", "--git-dir") else None  # not a repository, so git will refuse
    refs = {parts[0]: parts[1] for parts in map(str.split, listed.splitlines()) if len(parts) == 2}

    tips, gone = {}, set()
    for d in group:
        ref = f"refs/remotes/{d.remote}/{d.name}" if d.remote is not None else f"refs/heads/{d.name}"
        tip = tip_on_remote(folder, d, refs) if d.remote is not None else refs.get(ref, "")
        if tip is None:
            return cannot_tell
        if tip:
            gone.add(ref)
            if git(folder, "cat-file", "-e", f"{tip}^{{commit}}") is None:
                return Decision("ask", f"The branch {d.name} on {d.remote} has commits that were never fetched here, so deleting it could lose "
                                       "somebody's work. Run git fetch first to see them. This only goes ahead with a yes from the user.")
            tips[tip] = d.name
    kept = [commit for ref, commit in refs.items() if ref not in gone]
    tips = {tip: name for tip, name in tips.items() if not already_in_main(folder, tip, {r: c for r, c in refs.items() if r not in gone})}
    if not tips:
        return None
    lost = git(folder, "log", "--stdin", "--format=%an", stdin="\n".join([*tips, *(f"^{commit}" for commit in kept)]) + "\n")
    if lost is None:
        return cannot_tell
    if not lost.strip():
        return None

    authors = lost.splitlines()
    people = [re.sub(r"[^\w .'-]", "", name)[:40] for name in dict.fromkeys(authors)]
    who = ", ".join(people[:3]) + (" and others" if len(people) > 3 else "")
    count = "1 commit" if len(authors) == 1 else f"{len(authors)} commits"
    newest = {tip: name for tip, name in tips.items() if not any(tip != other and contains(folder, other, tip) for other in tips)}
    names = {tip: name if list(newest.values()).count(name) == 1 else f"{name}-{tip[:4]}" for tip, name in newest.items()}
    tags = " && ".join(f"git tag backup/{name} {tip[:10]}" for tip, name in list(names.items())[:3])
    return Decision("ask", f"This deletes the last copy of {' and '.join(dict.fromkeys(tips.values()))}. {count} by {who} would be lost, because "
                           f"no other branch or tag has them. To keep them, run this first: {tags}. "
                           "This only goes ahead with a yes from the user.")


def check(event):
    if event.get("tool_name") != "Bash":
        return None
    command, cwd = str(event["tool_input"].get("command", "")), event.get("cwd")
    found = list(deletions(command, cwd))
    if not any(d.forced for d in found):
        return None
    if any(d.folder is None or is_unknown(d.name) or is_unknown(d.remote or "") for d in found):
        return Decision("deny", "This deletes branches, but the command doesn't show which ones or in which folder, so it can't be checked for "
                                "unmerged commits. List the branches first, then write out their names in the command.")
    results = [check_folder(folder, [d for d in found if d.folder == folder]) for folder in dict.fromkeys(d.folder for d in found)]
    result = next((result for result in results if result), None)
    if result and any(action in SAVES_WORK for _, action, _ in git_commands(command, cwd)):
        return Decision("deny", "This command does more than delete a branch, and what is lost depends on the other steps. "
                                "Run those first, then delete the branch in a separate command so that it can be checked.")
    return result
