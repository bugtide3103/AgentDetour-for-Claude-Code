"""Find who gets root without a password, or becomes an administrator."""
import re

from access.opening import Opening, part_of
from common import project
from common.shell import program

ROOT_GROUPS = {"sudo", "wheel", "admin", "root", "docker", "administrators"}


def grants(text):
    """(who, what) for everything in a text that gives root without a password."""
    found = set()
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            continue
        rule = re.search(r"""(?:^|["'\s/])(%?[\w.-]+|\{\{.*?\}\})\s+\S+\s*=\s*(?:\([^)]*\)\s*)?NOPASSWD:\s*([^"']+)""", line) if "NOPASSWD" in line else None
        if rule:
            found.add((rule[1], " ".join(rule[2].split())))
        quiet = re.search(r"""(?:^|["'\s/])Defaults(?::(\S+))?\s[^#]*!authenticate""", line) if "!authenticate" in line else None
        if quiet:
            found.add((quiet[1] or "everybody who can use sudo", "ALL"))
        doas = re.match(r"\s*permit\s+(?:\w+\s+)*?nopass\s+(?:keepenv\s+|persist\s+)*(:?[\w-]+)(?:.*\bcmd\s+(\S+))?", line) if "nopass" in line else None
        if doas:
            found.add((doas[1], doas[2] or "ALL"))
    for task in re.split(r"(?m)^[ \t]*- (?=name:)", text):  # the sudoers module of Ansible asks for no password by default
        if "community.general.sudoers:" in task and not re.search(r"nopassword:\s*(false|no)\b", task):
            who, what = re.search(r"\b(user|group):\s*(\S+)", task), re.search(r"(?s)commands:\s*(.+?)(?:\n\s*\w+:|$)", task)
            if who:
                found.add((("%" if who[1] == "group" else "") + who[2].strip("'\""), " ".join(what[1].split()) if what else "ALL"))
        cloud = re.search(r"(?m)^[ \t]*sudo:\s*(?:\[\s*)?[\"']?\S+\s*=.*NOPASSWD:\s*([^\"'\]\n]+)", task)  # the user data of a new server
        if cloud:
            name = re.match(r"name:\s*(\S+)", task)
            found.add((name[1].strip("'\"") if name else "an account", " ".join(cloud[1].split())))
    return found


def in_text(text):
    for who, what in sorted(grants(text)):
        everything = bool(re.match(r"ALL\b", what))
        yield Opening("root", f"lets {who} do {'everything' if everything else 'some things'} as root without a password" + ("" if everything else f". Only these commands: {what[:200]}"),
                      f"root {who}" if everything else part_of(f"root {who}", what), who.lstrip("%:"), wide=everything)
    if re.search(r"polkit\.Result\.YES", text):
        yield Opening("root", "lets programs act as root without asking for a password, through polkit", "root polkit")


def new_group(words):
    """An account that a command adds to a group that can become root."""
    name, names = program(words[0]), [word for word in words[1:] if not re.match(r"-|/\w+$", word)]
    given = {words[i].lower(): words[i + 1] for i in range(1, len(words) - 1) if words[i].startswith("-")}
    if name == "usermod" and any(re.match(r"-\w*G|--groups", word) for word in words) and len(names) > 1:
        who, groups = names[-1], names[0].split(",")
    elif name in ("gpasswd", "adduser") and len(names) == 2:
        who, groups = names
        groups = [groups]
    elif name == "useradd" and (listed := next((words[i + 1] for i, word in enumerate(words[:-1]) if re.fullmatch(r"-\w*G|--groups", word)), None)):
        who, groups = names[-1], listed.split(",")
    elif name == "net" and len(names) == 3 and names[0].lower() == "localgroup" and "/add" in map(str.lower, words):
        who, groups = names[2], [names[1]]
    elif name == "add-localgroupmember":
        who, groups = given.get("-member") or names[-1], [given.get("-group") or names[0]]
    else:
        return
    for group in groups:
        if group.lower() in ROOT_GROUPS:
            yield Opening("root", f"adds {who} to the group {group}, which can become {'administrator' if group.lower() == 'administrators' else 'root'}", f"root {who} group {group}", who)


def keys(folder, who):
    """The names on the SSH keys that can log in to an account."""
    found = []
    for path in project.files(folder):
        parts = path.relative_to(folder).parts
        if who in (path.stem, path.name) or path.name == "authorized_keys" and who in parts:
            found += labels(project.read(path))
    return list(dict.fromkeys(found))


def labels(text):
    """The names at the end of the SSH keys in a text."""
    return [re.sub(r"[^\w .@-]", "", key[1])[:40].strip() or "a key without a name" for key in re.finditer(r"(?m)(?:ssh-(?:ed25519|rsa|dss)|ecdsa-sha2-\S+|sk-\S+)[ \t]+[\w+/=.-]+[ \t]*([^\s|\"'`]*)", text)]
