"""Look up whether something holds secrets or personal data. It only reads, and never returns a value, only its name.

A secret is a password, key or token. Personal data is about people: a table with email addresses, a list of customers.
"""
import base64
import binascii
import csv
import gzip
import hashlib
import io
import json
import os
import re
import secrets
import sqlite3
import subprocess
import tarfile
import threading
import time
import zipfile
from contextlib import closing
from fnmatch import fnmatch
from pathlib import Path
from typing import NamedTuple
from urllib.parse import unquote

import branches
import log
import mask
import project

SECONDS = 6
MOST_BYTES = 3_000_000       # of one file
MOST_FILES = 4000
MOST_HISTORY = 20_000_000
SKIP = {"node_modules", ".venv", "venv", "__pycache__"}
LOCKS = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "uv.lock", "Cargo.lock", "composer.lock", "Gemfile.lock", "go.sum"}
MANIFESTS = {"package.json", "composer.json", "manifest.json", "tsconfig.json"}
CODE = {".py", ".js", ".ts", ".tsx", ".jsx", ".mjs", ".cjs", ".rb", ".go", ".rs", ".java", ".kt", ".cs", ".php", ".c", ".h", ".cpp", ".swift", ".scala", ".lua", ".dart", ".vue", ".svelte"}
DATA = {".csv", ".tsv", ".json", ".jsonl", ".ndjson", ".log", ".txt", ".sql", ".xml", ".eml", ".vcf", ".dump", ".bak"}
STORES = {".p12", ".pfx", ".jks", ".keystore", ".kdbx", ".ppk"}
DATABASES = {".db", ".sqlite", ".sqlite3", ".db3"}
EXAMPLE = re.compile(r"\.(?:example|sample|template|dist|defaults?)\b|^example\.", re.IGNORECASE)
FOR_TESTS = re.compile(r"(?:^|[\\/])(?:tests?|__tests__|specs?|fixtures|examples?|docs?|testdata|mocks?)[\\/]|(?:^|[\\/])test_|[._](?:test|spec)\.|\.(?:md|rst)$|(?:^|[\\/])(?:README|CHANGELOG)", re.IGNORECASE)
PLACEHOLDER = re.compile(r"""x+|\W+|<.*|\[.*|\{.*|%.*|\$.*|(?:your|some|insert|enter|put|add|paste|replace|change)[-_ ].*
    |.*(?:change[-_]?me|example|placeholder|dummy|redacted|removed|hidden|masked|xxxx|\*\*\*|your[-_]).*|\[?secret\]?|none|null|true|false|undefined|unset|empty|todo
    |passw(?:or)?d\d*|pass|token|key|test\w{0,4}|root|admin|postgres(?:ql)?|mysql|maria(?:db)?|redis|user(?:name)?|guest|default|local(?:host)?|dev(?:elopment)?|prod(?:uction)?|letmein|12345\d*""", re.VERBOSE | re.IGNORECASE)
NOT_SECRET = re.compile(r"(?:public|cache|primary|foreign|sort|partition|object|storage|row|idempotency|translation|i18n|s3|file|index|group|publishable|site)[_-]?key|(?:csrf|next|page|continuation|max|num)[_-]?tokens?"
                        r"|[_-](?:id|url|uri|name|count|file|path|length|type|expiry|expires\w*|ttl|hash|len|prefix|header|field|label|hint|version|encryption|policy|method|algorithm|mode|type|strategy|provider|reset\w*)$", re.IGNORECASE)
# Only lines with one of these are worth a closer look, which is slow
HINTS = ("passw", "passphrase", "_pwd", "-pwd", "_pass", "-pass", "secret", "token", "credential", "_key", "-key", "apikey", "accesskey", "privatekey", "authorization", "bearer", "basic ", "cookie",
         "sk-", "sk_", "rk_", "ghp_", "gho_", "ghs_", "ghu_", "ghr_", "github_pat", "glpat", "xox", "npm_", "hf_", "aiza", "akia", "asia", "mysql", "mariadb", "curl", "?sig", "&sig", "?key", "&key", "?code", "&code")
TOKENS = {"sk_": "a Stripe key", "rk_": "a Stripe key", "sk-ant": "an Anthropic API key", "sk-": "an API key", "gh": "a GitHub token", "glpat": "a GitLab token", "xox": "a Slack token", "npm_": "an npm token",
          "hf_": "a Hugging Face token", "AIza": "a Google API key", "AKIA": "an AWS key", "ASIA": "an AWS key"}
TOKEN = re.compile(r"\b(?:sk_|rk_|sk-|gh[opsur]_|github_pat_|glpat-|xox[a-z]-|npm_|hf_|AIza)[\w-]{16,}|\b(?:AKIA|ASIA)[A-Z0-9]{12,}")
PERSONAL = re.compile(r"e?[-_ ]?mail(?:[-_ ]?address)?|(?:mobile|phone|tel(?:ephone)?|fax)(?:[-_ ]?(?:no|nr|number))?|(?:home|postal|street|billing|shipping|delivery)?[-_ ]?address(?:[-_ ]?\d)?|street|iban|bic"
                      r"|(?:bank|account|card|credit[-_ ]?card)[-_ ]?(?:no|nr|number)|(?:date[-_ ]?of[-_ ]?)?birth(?:day|[-_ ]?date)?|dob|passport\w*|ssn|tax[-_ ]?id|passw\w*|\w*allerg\w*|health[-_ ]?(?:notes?|insurance|conditions?|issues?|records?)|diagnos\w*|medication\w*|salary|gender|religion"
                      r"|(?:first|last|full|sur|family|given|customer|guest|patient|member|contact)[-_ ]?name|emergency\w*|số[-_ ]điện[-_ ]thoại|địa[-_ ]chỉ|họ[-_ ]tên|cccd|cmnd", re.IGNORECASE)
PEOPLE = re.compile(r"customers?|users?|patients?|guests?|members?|clients?|contacts?|employees?|staff|people|persons?|subscribers?|students?|applicants?|donors?|tenants?|accounts?|khach\w*|nhan_?vien", re.IGNORECASE)
EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]{1,64}@(?!example\.(?:com|org|net)\b)[\w-]+(?:\.[\w-]+)+(?<!gserviceaccount\.com)\b")
IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,3})?\b")
ENOUGH = 3  # so many different email addresses are a list of people, and not just a contact


class Finding(NamedTuple):
    kind: str       # secret | personal
    what: str       # its name or what is in it, never the value
    where: str      # the file, commit or command it is in
    mark: str = ""  # a fingerprint of a secret, to recognize it later
    only: bool = False  # the file is there for its secrets, such as .env


# Fingerprints ---------------------------------------------------------------------------------------

def key():
    """A random key that stays on this computer, so that a fingerprint can't be looked up in a list of passwords."""
    path = log.folder().parent / "fingerprints"
    try:
        found = path.read_bytes()
        if len(found) == 32:
            return found
    except OSError:
        pass
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with log.locked(path.parent / ".fingerprints-lock"):
        if path.is_file() and path.stat().st_size == 32:  # another hook was faster
            return path.read_bytes()
        new = secrets.token_bytes(32)
        with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0), 0o600), "wb") as f:
            f.write(new)
        return new


def fingerprint(value, known_key=None):
    return hashlib.blake2b(value.encode("utf-8", "replace"), digest_size=6, key=known_key or key()).hexdigest()


def recognized(text, marks):
    """(value, name, fingerprint) for every word in a text that is a secret we have seen before."""
    known_key = key() if marks else None
    for word in list(dict.fromkeys(re.findall(r"[^\s\"'`=,;<>(){}\[\]\\]{6,200}", text)))[:20_000] if marks else []:
        for part in {word, word.rpartition(":")[2].partition("@")[0], word.strip(".:")}:
            if len(part) >= 6 and (mark := fingerprint(part, known_key)) in marks:
                yield part, marks[mark], mark


# Values ---------------------------------------------------------------------------------------------

def real(value):
    """Whether a value next to a name such as token looks like one, and not like code or an example."""
    return (len(value) >= 8 and not PLACEHOLDER.fullmatch(value) and re.search(r"\d", value) and re.search(r"[A-Za-z]", value) and not re.search(r"[(){}\[\]<>$,]|^\w+://|^[./~]|^\d{4}-\d\d-\d\d", value)
            and not re.fullmatch(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+", value)) is True or bool(len(value) >= 8 and mask.looks_random(value) and not PLACEHOLDER.fullmatch(value))


def random(value):
    """Whether a key or token looks generated. A password can be a word, but these can't."""
    if not re.search(r"\d", value):
        return len(value) >= 32 and mask.looks_random(value)
    return mask.looks_random(value) or sum(c.isdigit() for c in value) >= 3 and not re.fullmatch(r"(?:[A-Za-z]+[-_./:]?)+\d{0,4}", value)


def worth_a_look(text):
    """The lines that could hold a secret."""
    lower, found = text.lower(), {}
    if len(lower) != len(text):  # a few letters get longer, and then the places don't fit
        lower = text
    for hint in (*HINTS, "://"):
        at = lower.find(hint)
        while at >= 0:
            start, end = text.rfind("\n", 0, at) + 1, text.find("\n", at)
            end = len(text) if end < 0 else end
            if end - start < 20_000 and (hint != "://" or "@" in text[at:end]):
                found[start] = text[start:end].rstrip("\r")
            at = lower.find(hint, end)
    return [found[start] for start in sorted(found)]


def name_of(text):
    """The name in front of a value, as in DB_PASSWORD=..."""
    found = re.findall(r"[\w.-]*(?:" + mask.NAME + ")", text, re.IGNORECASE)
    return found[-1].strip(".-") if found else ""


def in_env(text):
    """{value: name} for the secrets in the text of a .env file."""
    return {value: name for value, name in mask.env_values(text).items() if not PLACEHOLDER.fullmatch(value)}


def in_line(line, code, distinctive):
    """(name, value) of the secrets in a line of text."""
    for found in TOKEN.finditer(line):
        if not PLACEHOLDER.fullmatch(found[0]) and random(re.sub(r"^[A-Za-z]+[-_]", "", found[0])):
            yield next(name for start, name in TOKENS.items() if found[0].startswith(start)) if found[0][:10] != "github_pat" else "a GitHub token", found[0]
    if distinctive:
        return
    for found in re.finditer(r"""(\w+)://([^\s/:@"']*):([^\s/"'@]+)@([\w.-]+)""", line):
        if not PLACEHOLDER.fullmatch(found[3]) and not re.fullmatch(r"localhost|127\..*|0\.0\.0\.0", found[4]) and len(found[3]) >= 4:
            yield f"the password for {found[1]}://{found[4]}", found[3]
    for i, rule in enumerate(mask.RULES):
        for found in rule.finditer(line):
            value, before = found["s"], found[0][:found.start("s") - found.start()]
            if "://" in before or mask.REFERENCE.fullmatch(value) or TOKEN.match(value) or not real(value):
                continue
            name = name_of(line[max(0, found.start("s") - 100):found.start("s")])
            if re.search(r"authorization|bearer|basic", before, re.IGNORECASE):
                if len(value) >= 12:
                    yield "a login in an Authorization header", value
            elif re.match(r"\\*[\"']?cookie", before, re.IGNORECASE):
                yield "a cookie", value
            elif name and not NOT_SECRET.search(name) and (random(value) or re.search(r"pass|pwd", name, re.IGNORECASE)) and not (code and not before.rstrip().endswith(('"', "'"))):
                yield name, value


def decoded(text):
    """What is in text that was encoded with base64, hex or for a web address."""
    if "%" in text:
        yield unquote(text)
    for i, found in enumerate(re.finditer(r"[A-Za-z0-9+/_-]{16,}(?:\s?[\r\n]+[A-Za-z0-9+/_-]{4,})*={0,2}", text)):
        if i > 200:
            return
        word = re.sub(r"\s", "", found[0])
        for decode in ((bytes.fromhex,) if re.fullmatch(r"(?:[0-9a-fA-F]{2})+", word) else (base64.b64decode, base64.urlsafe_b64decode)):
            try:
                inner = decode(word + "=" * (-len(word) % 4) if decode is not bytes.fromhex else word).decode("utf-8")
            except (ValueError, binascii.Error):
                continue
            if sum(c.isprintable() or c in "\r\n\t" for c in inner) > 0.95 * len(inner):
                yield inner
                break


def valid_iban(text):
    text = text.replace(" ", "")
    return 15 <= len(text) <= 34 and int("".join(str(int(c, 36)) for c in text[4:] + text[:4])) % 97 == 1


# Looking --------------------------------------------------------------------------------------------

class Look:
    def __init__(self, folder=None, seconds=SECONDS, remembered=None, carried=None):
        """remembered is {fingerprint: name} for secrets that were seen before. carried is {path: [(name, fingerprint)]} for files that hold one in a form that can't be read."""
        self.folder = folder
        self.until = time.monotonic() + seconds
        self.known = {}
        self.carried, self.key = carried or {}, None
        self.partly = False  # there was too much to look at everything
        for where in dict.fromkeys(filter(None, (str(project.root(folder)) if folder else None, folder))):
            for path in Path(where).glob(".env*"):
                if path.is_file() and not EXAMPLE.search(path.name):
                    self.known |= in_env(project.read(path))
        now = self.marks() if remembered else {}
        self.remembered = {mark: name for mark, name in (remembered or {}).items() if mark not in now}  # the others are found by their value

    def marks(self):
        """{fingerprint: name} of the secrets in .env."""
        self.key = self.key or key()
        return {fingerprint(value, self.key): name for value, name in self.known.items()}

    def secret(self, value, name, where, only=False):
        self.key = self.key or key()
        return Finding("secret", name, where, fingerprint(value, self.key), only)

    def late(self):
        if time.monotonic() > self.until:
            self.partly = True
        return self.partly

    # Text -----------------------------------------------------------------------------------------

    def secrets(self, text, where, name="", encoded=False):
        """The secrets in a text. Name is the name of the file it comes from."""
        found = {}
        base = re.split(r"[\\/]", name)[-1]
        if base.startswith(".env") or base.endswith(".env"):
            if EXAMPLE.search(base):
                return []
            found = {value: self.secret(value, label, where, True) for value, label in in_env(text).items()}
        for value, label in self.known.items():
            if value not in found and not (re.fullmatch(r"[a-z]+|[A-Z]+|\d+", value) and len(value) < 12) and value in text and re.search(rf"(?<![A-Za-z0-9]){re.escape(value)}(?![A-Za-z0-9])", text):
                found[value] = self.secret(value, label, where)
        if begin := re.search(r"-----BEGIN [A-Z ]*PRIVATE KEY-----\s*(?:\\n)?([A-Za-z0-9+/=\s\\]{40,})", text):
            found[begin[1]] = self.secret(begin[1].strip()[:200], "a private key", where, not Path(name).suffix in CODE | DATA)
        distinctive = bool(FOR_TESTS.search(name)) or base in LOCKS
        if base not in LOCKS:
            for line in worth_a_look(text):
                for label, value in in_line(line, Path(name).suffix in CODE, distinctive):
                    if value not in found and not any(value in other for other in found):
                        found[value] = self.secret(value, label, where)
        for value, label, mark in recognized(text, self.remembered):
            found.setdefault(value, Finding("secret", label, where, mark))
        if not encoded and base not in LOCKS and not Path(name).suffix in CODE:
            for inner in decoded(text[:400_000]):
                for finding in self.secrets(inner, where, encoded=True) or [self.secret(value, label, where) for value, label in in_env(inner).items() if re.search(r"(?m)^\w+=", inner)]:
                    if finding.mark not in {other.mark for other in found.values()}:
                        found[finding.mark] = finding._replace(what=f"{finding.what} (encoded)")
        return list(found.values())

    def personal(self, text, where, name=""):
        """Lists of people in a text."""
        suffix, base = Path(name).suffix.lower(), Path(name).name
        if suffix not in DATA or base in MANIFESTS | LOCKS or FOR_TESTS.search(name) and suffix == ".txt":
            return []
        found = []
        first = text.lstrip("\ufeff").partition("\n")[0]
        mark = max(",;\t|", key=first.count)
        if suffix in (".csv", ".tsv", ".txt", ".dump") and first.count(mark):
            try:
                header, *rows = [row for _, row in zip(range(100_000), csv.reader(io.StringIO(text.lstrip("\ufeff")), delimiter=mark))]
            except (csv.Error, ValueError):
                header, rows = [], []
            columns = [column.strip() for column in header if PERSONAL.fullmatch(column.strip()) or column.strip().lower() == "name" and PEOPLE.search(base)]
            if columns and any(rows):
                found.append(f"{count(rows, 'row')} with {listed(columns)}")
        elif suffix in (".json", ".jsonl", ".ndjson"):
            keys = [key for key in re.findall(r'"([\w -]{2,40})"\s*:\s*(?:"[^"]|\d)', text) if PERSONAL.fullmatch(key)]
            if len(set(keys)) > 1 or len(keys) >= ENOUGH:
                found.append(f"records with {listed(dict.fromkeys(keys))}")
        elif suffix in (".sql", ".dump", ".bak"):
            filled = {name.lower() for name in re.findall(r"(?i)\b(?:insert\s+into|copy)\s+(?:\w+\.)?[\"`]?(\w+)", text)}
            for table, body in re.findall(r"(?is)create\s+table\s+(?:if\s+not\s+exists\s+)?(?:\w+\.)?[\"`]?(\w+)[\"`]?\s*\((.*?)\)\s*;", text):
                columns = [column for column in re.findall(r"(?m)(?:^|,)\s*[\"`]?(\w+)", body) if PERSONAL.fullmatch(column)]
                if columns and table.lower() in filled:
                    found.append(f"the table {table} with {listed(columns)}")
        if not found:
            people = {address.lower() for address in EMAIL.findall(text) if not re.match(r"(?:no-?reply|support|info|hello|contact|git|admin)@", address)}
            if len(people) >= ENOUGH:
                found.append(f"{len(people)} email addresses")
            if numbers := {number for number in IBAN.findall(text) if valid_iban(number)}:
                found.append(f"{count(numbers, 'bank account')}")
        return [Finding("personal", what, where) for what in found]

    # Files ----------------------------------------------------------------------------------------

    def data(self, data, where, name, depth=0):
        """What is in the content of a file."""
        if data[:16] == b"SQLite format 3\0":
            return self.database(data, where)
        if depth < 2 and data[:2] == b"\x1f\x8b" or data[:4] == b"PK\x03\x04" or Path(name).suffix == ".tar":
            return self.archive(data, where, name, depth)
        if Path(name).suffix.lower() in STORES:
            return [Finding("secret", "a store of keys or passwords", where, self.secret(hashlib.sha256(data).hexdigest(), "", "").mark, True)]
        if data[:2] in (b"\xff\xfe", b"\xfe\xff"):  # what > writes in PowerShell
            text = data.decode("utf-16", "replace")
        elif b"\0" in data[:2000]:
            return [self.secret(value, label, where) for value, label in self.known.items() if len(value) >= 8 and value.encode() in data]
        else:
            text = data.decode("utf-8", "replace")
        return self.secrets(text, where, name) + self.personal(text, where, name)

    def archive(self, data, where, name, depth):
        found = []
        try:
            if data[:2] == b"PK":
                with zipfile.ZipFile(io.BytesIO(data)) as archive:
                    members = [(info.filename, lambda info=info: archive.read(info)) for info in archive.infolist() if not info.is_dir() and info.file_size <= MOST_BYTES]
                    office = Path(name).suffix.lower() in (".xlsx", ".docx", ".pptx", ".ods", ".odt")
                    for inner, read in members[:500]:
                        if self.late():
                            break
                        found += self.data(read(), where if office else f"{where}, {inner}", f"{Path(inner).stem}.txt" if office else inner, depth + 1)
            else:
                try:
                    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
                        for _, info in zip(range(2000), archive):
                            if info.isfile() and info.size <= MOST_BYTES and not self.late():
                                found += self.data(archive.extractfile(info).read(), f"{where}, {info.name}", info.name, depth + 1)
                except tarfile.ReadError:
                    with gzip.open(io.BytesIO(data)) as packed:
                        found += self.data(packed.read(MOST_BYTES), where, Path(name).stem, depth + 1)
        except (OSError, EOFError, ValueError, RuntimeError, zipfile.BadZipFile, tarfile.TarError, NotImplementedError):
            self.partly = True  # damaged, or with a password
        return found

    def database(self, data, where, path=None):
        found = []
        try:
            with closing(sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True, timeout=1) if path else sqlite3.connect(":memory:")) as conn:
                if path is None:
                    conn.deserialize(data[:18] + b"\x01\x01" + data[20:])  # as if it had no write-ahead log
                for (table,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'").fetchall():
                    quoted = table.replace('"', '""')
                    columns = [row[1] for row in conn.execute(f'PRAGMA table_info("{quoted}")') if PERSONAL.fullmatch(row[1]) or row[1].lower() == "name" and PEOPLE.search(table)]
                    if columns and (rows := conn.execute(f'SELECT count(*) FROM (SELECT 1 FROM "{quoted}" LIMIT 100000)').fetchone()[0]):
                        found.append(Finding("personal", f"{rows:,} row{'s' * (rows != 1)} of {table} with {listed(columns)}", where))
        except (sqlite3.Error, OSError, ValueError):
            self.partly = True
        return found

    def short(self, path):
        try:
            return Path(path).relative_to(self.folder).as_posix() if self.folder else str(path)
        except ValueError:
            return str(path)

    def file(self, path):
        path = Path(path)
        sealed = self.carried.get(os.path.normcase(os.path.normpath(path)), []) if self.carried else []
        found = self.content(path)
        return found + [Finding("secret", f"{name} (packed or encoded)", self.short(path), mark) for name, mark in sealed if mark not in {finding.mark for finding in found}]

    def content(self, path):
        try:
            with open(path, "rb") as f:
                start = f.read(16)
                if start == b"SQLite format 3\0":
                    return self.database(b"", self.short(path), path)
                data = start + f.read(20 * MOST_BYTES if start[:2] in (b"PK", b"\x1f\x8b") else MOST_BYTES)
                self.partly = self.partly or bool(f.read(1))
        except OSError:
            self.partly = True
            return []
        return self.data(data, self.short(path), self.short(path))

    def files(self, paths, left_out=()):
        """What is in files and folders, without what the patterns in left_out match."""
        found, number = [], 0
        for start in dict.fromkeys(map(str, paths)):
            if not os.path.isdir(start):
                found += self.file(start)
                continue
            for where, folders, names in os.walk(start):
                relative = Path(where).relative_to(start).as_posix()
                skipped = lambda name: any(fnmatch(name, rule.strip("/*") or "*") or fnmatch(f"{relative}/{name}".removeprefix("./"), rule.strip("/")) for rule in left_out)
                if ".git" in folders and not skipped(".git"):
                    found += self.history(where, None, ("--everything",), now=False)
                folders[:] = [name for name in folders if name not in SKIP and name != ".git" and not skipped(name)]
                for name in names:
                    number += 1
                    if number > MOST_FILES or self.late():
                        self.partly = True
                        return merged(found)
                    if not skipped(name):
                        found += self.file(Path(where, name))
        return merged(found)

    # Git ------------------------------------------------------------------------------------------

    def history(self, folder, remote, refs=(), now=True):
        """What is in the commits that a push would send. The remote already has the others. None means the usual remote."""
        branch = (branches.git(folder, "symbolic-ref", "-q", "--short", "HEAD") or "").strip()
        remotes = (branches.git(folder, "remote") or "").split()
        remote = remote or (branches.git(folder, "config", f"branch.{branch}.remote") or "").strip() or ("origin" if "origin" in remotes else None)
        names = {"--all": "--branches", "--tags": "--tags", "--everything": "--all"}
        wanted = [names.get(ref) or ref.lstrip("+").partition(":")[0] for ref in refs]
        if not [ref for ref in wanted if ref not in ("--tags", "")]:
            wanted += ["HEAD"]
        has = [] if "--everything" in refs else ["--not", f"--remotes={remote}"] if remote in remotes else []
        text = self.output(folder, "log", "-p", "-U0", "--no-color", "--no-ext-diff", "--no-textconv", "--format=%x00%h", *filter(None, wanted), *has, "--", ".",
                           ":(exclude,glob)**/node_modules/**", *(f":(exclude,glob)**/{name}" for name in LOCKS))
        if text is None:
            return []
        found = []
        for commit in text.split("\0")[1:]:
            number, _, rest = commit.partition("\n")
            for part in re.split(r"(?m)^diff --git ", rest)[1:]:
                if self.late():
                    return merged(found)
                if binary := re.search(r"(?m)^Binary files .* and \"?b/(.+?)\"? differ$", part):
                    if Path(binary[1]).suffix.lower() in DATABASES | STORES | {".zip", ".gz", ".tgz", ".xlsx"}:
                        data = self.output(folder, "show", f"{number}:{binary[1]}", raw=True)
                        found += self.data(data or b"", f"{binary[1]} in commit {number}", binary[1])
                    continue
                name = re.search(r'(?m)^\+\+\+ "?b/(.+?)"?\t?$', part)
                added = "\n".join(line[1:] for line in part[name.end():].split("\n") if line.startswith("+")) if name else ""
                if added:
                    gone = now and not os.path.exists(Path(project.root(folder), name[1]))
                    where = f"{name[1]} in commit {number}{', although the file is gone now' if gone else ''}"
                    found += self.secrets(added, where, name[1]) + self.personal(added, where, name[1])
        return merged(found)

    def output(self, folder, *args, raw=False):
        """The start of what a git command prints, without waiting too long."""
        try:
            run = subprocess.Popen(["git", "-C", str(folder), "-c", "core.quotePath=false", *args], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, env={**os.environ, **branches.QUIET})
        except OSError:
            return None
        timer = threading.Timer(max(0.1, self.until - time.monotonic()), run.kill)
        timer.start()
        try:
            data = run.stdout.read(MOST_HISTORY)
            self.partly = self.partly or len(data) == MOST_HISTORY or not timer.is_alive()
        finally:
            timer.cancel()
            run.kill()
            run.stdout.close()
            run.wait()
        return data if raw else data.decode("utf-8", "replace")

    # What an action sends -------------------------------------------------------------------------

    def references(self, text):
        """Secrets that a command takes from the environment, such as $API_KEY."""
        names = {name: value for value, name in self.known.items()}
        for name in dict.fromkeys(re.findall(r"\$(?:env:|\{)?(\w+)", text)):
            value = names.get(name) or os.environ.get(name) or ""
            if name in names or re.search(mask.NAME, name, re.IGNORECASE) and not NOT_SECRET.search(name):
                yield self.secret(value or f"${name}", name, "the environment")

    def sending(self, sending):
        """Everything sensitive in what would be sent, without the login. See sending.Sending."""
        found = self.source(sending.source, () if sending.kind == "git" else sending.detail, sending.name)
        if sending.kind == "git" and sending.folder:
            found += self.history(sending.folder, sending.to, sending.detail)
        return merged(found)

    def source(self, source, left_out=(), name=""):
        """Everything in what a command reads or prints, see sending.Source."""
        found = self.files(source.files, left_out) + self.text(source.text, name)
        if "environment" in source.special:
            names = [name for name in os.environ if re.search(mask.NAME, name, re.IGNORECASE) and not NOT_SECRET.search(name)]
            found.append(Finding("secret", f"all environment variables{f', with {listed(names)}' if names else ''}", "the environment", "environment"))
        if "database dump" in source.special:
            found.append(Finding("personal", "a copy of a whole database", "the database"))
        return merged(found)

    def text(self, text, name=""):
        return merged([*self.secrets(text, "the command" if not name else self.short(name), name), *self.references(text), *(self.personal(text, self.short(name), name) if name else [])]) if text.strip() else []


def merged(found):
    """Every secret and every list of people once. The file that is there for its secrets is the best place to name."""
    best = {}
    for finding in sorted(found, key=lambda finding: not finding.only):
        best.setdefault((finding.kind, finding.mark or finding.what, "" if finding.mark else finding.where), finding)
    return list(best.values())


def count(things, name):
    return f"{len(things):,} {name}{'s' * (len(things) != 1)}"


def listed(names, most=5):
    names = list(names)
    return ", ".join(names[:most]) + (f" and {len(names) - most} more" if len(names) > most else "")


def describe(found, most=6):
    """The findings as text, sorted by where they are."""
    places = {}
    for finding in found:
        places.setdefault(finding.where, []).append(finding.what)
    parts = [f"{listed(dict.fromkeys(what), most)} ({where})" for where, what in places.items()]
    return "; ".join(parts[:most]) + (f"; and {len(parts) - most} more places" if len(parts) > most else "")
