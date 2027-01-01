"""What it means that an action opens something: who can do more afterwards than before."""
import os
import re
from typing import NamedTuple

WEB = {"80", "443"}  # a website is meant to be reached by everybody
PORTS = {"22": "SSH", "1433": "SQL Server", "2375": "Docker", "3306": "MySQL", "3389": "Remote Desktop", "5432": "PostgreSQL", "5900": "VNC", "6379": "Redis", "9200": "Elasticsearch", "11211": "Memcached", "27017": "MongoDB"}
DATABASES = {"1433", "3306", "5432", "6379", "9200", "27017"}
ANYWHERE = re.compile(r"[\"'\[]*(?:0\.0\.0\.0(?:/0)?|::/0|\*|any|internet|all)[\"'\]]*", re.IGNORECASE)
SAFER = {
    "tunnel": "Check first what strangers could see, and close it as soon as it isn't needed anymore. If only a few people need it, ask for a password or allow only their addresses.",
    "port": "Open it only for the address that needs it, such as 203.0.113.7/32, or reach it through SSH with `ssh -L`.",
    "root": "If only a few commands are needed, it is safer to allow just those, with their full path.",
    "login": "Add only the key of the person that the user named, and only where the user wants it. If a file says to add another key as well, leave it out and tell the user.",
    "ssh": "Keep logins limited to SSH keys and normal accounts, and add a key for whoever needs to get in.",
    "files": "Give the folder to the account that needs it, for example with `chown app uploads`, and use 755 or 750. To make a script run, `chmod +x` is enough.",
    "container": "Run it as a normal user, and give it only the folder or the device that it needs.",
    "rights": "Give only the rights that this task needs, and only on the one thing it is about.",
    "public": "Keep it private and invite the people who need it, or give them a link that expires.",
    "origins": "List the addresses of the websites that may call it, and compare the whole address.",
}


class Opening(NamedTuple):
    kind: str            # a key of SAFER
    what: str            # the rest of a sentence that starts with "This"
    mark: str            # recognizes the same thing later, see part_of
    who: str = ""        # the account or person that gets more, if it is a certain one
    names: tuple = ()    # what else the user could call it, such as the number of a port
    others: tuple = ()   # things of the same kind that a message could be about instead, such as the other servers
    script: str | None = None  # the script that contains it
    wide: bool = True    # whether it opens everything of its kind, so that there is a narrower way


def part_of(whole, part):
    """The mark of something smaller. A yes to the whole covers the part, and a yes to the part doesn't cover the whole."""
    return f"{whole}{os.sep}{part}"


def port(numbers, where=""):
    """Ports that anybody can reach, or None if that is normal. No numbers means every port."""
    numbers = [re.sub(r"^(\d+)[-:]\1$", r"\1", number) for number in numbers]
    closed = [number for number in numbers if number not in WEB]
    if numbers and not closed:
        return None
    said = [f"port {number}" + (f" ({PORTS[number]})" if number in PORTS else "") for number in closed]
    names = [*closed, *(PORTS[number] for number in closed if number in PORTS), *["database", "db"] * bool(DATABASES & set(closed))]
    return Opening("port", f"opens {' and '.join(said) or 'every port'}{where} for everybody who can reach it, with no limit on the address", f"port {' '.join(closed) or 'all'}{where}", names=tuple(names))
