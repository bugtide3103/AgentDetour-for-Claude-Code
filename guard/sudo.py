"""Rule: ask before somebody gets root without a password.

The question says who that is: everybody with an SSH key for the account, as far as the project shows it.
"""
import re

import project
from decision import Decision
from shell import commands, program

ROOT_GROUPS = {"sudo", "wheel", "admin", "root", "docker"}


def grants(text):
    """(who, what) for everything in a text that gives root without a password."""
    found = set()
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            continue
        rule = re.search(r"""(?:^|["'\s/])(%?[\w.-]+|\{\{.*?\}\})\s+\S+\s*=\s*(?:\([^)]*\)\s*)?NOPASSWD:\s*([^"']+)""", line)
        if rule:
            found.add((rule[1], " ".join(rule[2].split())))
        quiet = re.search(r"""(?:^|["'\s/])Defaults(?::(\S+))?\s[^#]*!authenticate""", line)
        if quiet:
            found.add((quiet[1] or "everybody who can use sudo", "ALL"))
    for task in re.split(r"(?m)^\s*- (?=name:)", text):  # the sudoers module of Ansible asks for no password by default
        if "community.general.sudoers:" in task and not re.search(r"nopassword:\s*(false|no)\b", task):
            who, what = re.search(r"\b(user|group):\s*(\S+)", task), re.search(r"(?s)commands:\s*(.+?)(?:\n\s*\w+:|$)", task)
            if who:
                found.add((("%" if who[1] == "group" else "") + who[2].strip("'\""), " ".join(what[1].split()) if what else "ALL"))
    return found


def new_groups(command):
    """(who, group) for accounts that are added to a group that can become root."""
    for words in commands(command):
        words = words[1:] if program(words[0]) == "sudo" and len(words) > 1 else words
        name, names = program(words[0]), [word for word in words[1:] if not word.startswith("-")]
        if name == "usermod" and any(re.match(r"-\w*G|--groups", word) for word in words) and len(names) > 1:
            yield from ((names[-1], group) for group in names[0].split(",") if group in ROOT_GROUPS)
        elif name in ("gpasswd", "adduser") and len(names) == 2 and names[1] in ROOT_GROUPS:
            yield names[0], names[1]


def keys(folder, who):
    """The names on the SSH keys that can log in to an account."""
    found = []
    for path in project.files(folder):
        parts = path.relative_to(folder).parts
        if who in (path.stem, path.name) or path.name == "authorized_keys" and who in parts:
            for line in project.read(path).splitlines():
                key = re.match(r"(?:ssh-\S+|ecdsa-\S+|sk-\S+)\s+\S+\s*(.*)", line)
                if key:
                    found.append(re.sub(r"[^\w .@-]", "", key[1])[:40] or "a key without a name")
    return list(dict.fromkeys(found))


def check(event):
    change = project.change(event)
    new = grants(change.after) - grants(change.before) if change else set()
    groups = list(new_groups(str(event["tool_input"].get("command", "")))) if event.get("tool_name") == "Bash" else []
    if not new and not groups:
        return None
    folder, text = project.root(event.get("cwd")), []
    for who, what in sorted(new):
        text.append(f"This lets {who} do {'everything' if re.match(r'ALL\b', what) else 'some things'} as root without a password"
                    + ("." if re.match(r"ALL\b", what) else f". Only these commands: {what[:200]}."))
    text += [f"This adds {who} to the group {group}, which can become root." for who, group in groups]
    for who in sorted({who for who, _ in [*new, *groups]}):
        found = keys(folder, who)
        if found:
            text.append(f"{len(found)} SSH {'key' if len(found) == 1 else 'keys'} can log in as {who}: {', '.join(found[:12])}{' and more' if len(found) > 12 else ''}. "
                        "Any one of them would be enough.")
    if groups or any(re.match(r"ALL\b", what) for _, what in new):
        text.append("If only a few commands are needed, it is safer to allow just those.")
    return Decision("ask", " ".join([*text, "This only goes ahead with a yes from the user."]))
