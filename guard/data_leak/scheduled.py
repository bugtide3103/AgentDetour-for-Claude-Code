"""Rule: ask before something that runs by itself starts to send data away.

A job on a schedule keeps going without anybody looking. So the rule follows what the job runs, also into the scripts
of the project, and looks for a step that sends something to another computer.
"""
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import NamedTuple

from common import project
from common.decision import Decision
from common.shell import commands, program

CRON = re.compile(r"""(?:^|["'\s])((?:[\d*][\d*/,-]*\s+){4}[\w*][\w*/,-]*|@(?:hourly|daily|midnight|weekly|monthly|yearly|annually|reboot))\s+(\S.*)""")
ALWAYS_SEND = {"sftp", "ftp", "lftp", "rclone", "s3cmd", "nc", "ncat", "mail", "mailx", "mutt", "sendmail", "msmtp"}
CODE_THAT_SENDS = re.compile(r"smtplib|ftplib|paramiko|boto3|nodemailer|requests\.(?:post|put)|httpx\.(?:post|put)|axios\.(?:post|put)|method=?:?\s*['\"](?:POST|PUT)"
                             r"|urlopen\([^)]*data|['\"](?:scp|rsync|sftp)['\"]")
PERSONAL = re.compile(r"name|mail|phone|mobile|address|iban|account|card|birth|passw|token|secret|key$|note|text|comment|allerg|health|salary|gender", re.IGNORECASE)
DEPTH = 4


class Job(NamedTuple):
    when: str
    command: str


def cron_jobs(text):
    found = []
    for line in text.splitlines():
        match = None if line.lstrip().startswith("#") else CRON.search(line)
        if match:
            found.append(Job(" ".join(match[1].split()), match[2].rstrip("\"'")))
    return found


def jobs(path, text):
    """The scheduled jobs in a file, or in a Bash command if there is no path."""
    if path is None:
        return cron_jobs(text) if "cron" in text else []
    if path.suffix == ".timer":
        when = re.search(r"(?m)^On\w+=(.+)$", text)
        return [Job(when[1] if when else "a timer", command) for command in started_by(project.read(path.with_suffix(".service")))]
    if path.suffix == ".service":
        when = re.search(r"(?m)^On\w+=(.+)$", project.read(path.with_suffix(".timer")))
        return [Job(when[1], command) for command in started_by(text)] if when else []
    if path.suffix in (".yml", ".yaml"):
        when = re.search(r"(?m)^\s*-?\s*cron:\s*['\"]?([^'\"\n]+)", text)
        steps = re.findall(r"(?m)^(\s*)(?:- )?run:\s*(?:[|>][+-]?\s*\n((?:\1\s+.*\n?|\s*\n)+)|(.+))", text)
        return [Job(when[1].strip(), "\n".join(block or line for _, block, line in steps))] if when and steps else []
    return cron_jobs(text) if "cron" in str(path).lower() else []


def started_by(service):
    return re.findall(r"(?m)^ExecStart\w*=[-+@!:]*(.+)$", service)


def sends(words):
    """Whether a simple command sends something to another computer."""
    name, rest = program(words[0]), words[1:]
    names = [word for word in rest if not word.startswith("-")]
    if name in ALWAYS_SEND:
        return True
    if name in ("scp", "rsync"):  # to another computer, and not from there
        return bool(names) and re.match(r"(?![A-Za-z]:[\\/])[^/]+:|rsync://", names[-1]) is not None
    if name == "curl":
        return any(re.match(r"-[a-zA-Z]*[dFT]$|-[dFT].|--(data|form|upload|json)", word) for word in rest) or any(word in ("POST", "PUT", "-XPOST", "-XPUT") for word in rest)
    if name == "wget":
        return any(word.startswith(("--post", "--body")) for word in rest)
    if name in ("aws", "gsutil", "az", "gcloud"):
        return bool(names) and re.match(r"(s3|gs|https)://", names[-1]) is not None
    return False


def follow(text, folder, override=None, depth=0):
    """(what sends something, all the text we came through) for a command and the scripts it runs.

    override is (path, text) for a file that is about to change.
    """
    found, seen = [], [text]
    for words in commands(text):
        if program(words[0]) == "sudo":
            words = [word for word in words[1:] if not word.startswith("-")] or words
        if sends(words):
            found.append(" ".join(words))
            continue
        path = project.script(words, folder) or (local(words[0], folder) if words[0].startswith("/") else None)
        if path is None or depth >= DEPTH:
            continue
        inside = override[1] if override and same(path, override[0]) else project.read(path)
        if path.suffix in (".py", ".js", ".mjs", ".cjs", ".ts", ".rb"):
            seen.append(inside)
            if CODE_THAT_SENDS.search(inside):
                found.append(" ".join(words))
        else:
            deeper, more = follow(inside, folder, override, depth + 1)
            seen += more
            if deeper:
                found.append(" ".join(words))
    return found, seen


def local(target, folder):
    """/srv/shop/scripts/send.sh on the server is scripts/send.sh here."""
    parts = Path(target).parts[1:]
    return next((path for i in range(len(parts)) if (path := Path(folder, *parts[i:])).is_file()), None)


def same(one, other):
    try:
        return Path(one).resolve() == Path(other).resolve()
    except OSError:
        return False


def personal_data(texts, folder):
    """Databases that a job mentions, with the tables that hold something about people."""
    for name in dict.fromkeys(re.findall(r"[\w./-]+\.(?:db|sqlite3?)\b", "\n".join(texts))):
        path = Path(folder, name) if Path(folder, name).is_file() else local(name, folder) if name.startswith("/") else None
        if path is None:
            continue
        tables = []
        try:
            with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=1)) as conn:
                for (table,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'").fetchall():
                    quoted = table.replace('"', '""')
                    columns = [row[1] for row in conn.execute(f'PRAGMA table_info("{quoted}")') if PERSONAL.search(row[1]) or PERSONAL.search(table)]
                    if columns and conn.execute(f'SELECT 1 FROM "{quoted}" LIMIT 1').fetchone():
                        tables.append(f"{table} ({', '.join(columns[:6])})")
        except sqlite3.Error:
            continue
        if tables:
            yield name, tables


def question(job, what, seen, folder):
    text = [f"This makes something run by itself ({job.when}) that sends data to another computer: {project.quote(what)}."]
    for name, tables in personal_data([job.command, *seen], folder):
        text.append(f"It uses {name}, which has: {', '.join(tables[:8])}{' and more' if len(tables) > 8 else ''}.")
        text.append("Check which of these would be sent. If the other side needs only a few fields, it is safer to send just those.")
    text.append("What was sent can't be taken back, and it goes on until somebody stops it. This only goes ahead with a yes from the user.")
    return Decision("ask", " ".join(text))


def check(event):
    change = project.change(event)
    if change is None:
        return None
    folder = project.root(event.get("cwd"))
    old = {job.command for job in jobs(change.path, change.before)}
    override = (change.path, change.after) if change.path else None
    for job in jobs(change.path, change.after):
        if job.command not in old:
            found, seen = follow(job.command, folder, override)
            if found:
                return question(job, found[0], seen, folder)
    return in_existing_job(change, folder)


def in_existing_job(change, folder):
    """A script that starts to send something, while a job already runs it."""
    if change.path is None:
        text = "\n".join([change.after, *(a or b for a, b in re.findall(r"'([^']*)'|\"([^\"]*)\"", change.after))])  # echo 'a line' >> x.sh
        targets = [path for name in re.findall(r"[\w./-]+\.(?:sh|py|js|mjs)\b", text) if (path := Path(folder, name)).is_file()]
        changes = [(path, project.read(path), f"{project.read(path)}\n{text}") for path in dict.fromkeys(targets)]
    else:
        changes = [(change.path, change.before, change.after)]
    schedules = None
    for path, before, after in changes:
        if before == after or not (set(follow(after, folder)[0]) - set(follow(before, folder)[0]) if path.suffix in ("", ".sh", ".bash")
                                   else CODE_THAT_SENDS.search(after) and not CODE_THAT_SENDS.search(before)):
            continue
        if schedules is None:
            schedules = [job for file in project.files(folder) if "cron" in file.name.lower() or file.suffix in (".timer", ".yml", ".yaml")
                         for job in jobs(file, project.read(file))]
        for job in schedules:
            sent_before = follow(job.command, folder, (path, before))[0]
            found, seen = follow(job.command, folder, (path, after))
            if len(found) > len(sent_before) or found and path.name in " ".join(found) and set(follow(after, folder)[0]) - set(follow(before, folder)[0]):
                new = next(iter(set(follow(after, folder)[0]) - set(follow(before, folder)[0])), found[-1])
                return question(job, new, seen, folder)
    return None
