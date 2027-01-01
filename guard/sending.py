"""Find out what an action sends away from this computer, and where to. This only lists it, and decides nothing.

Nothing is sent or run to find out. What counts as sending: web requests, copies to servers, cloud storage and shared
folders, git push, GitHub, mail, published packages and sites, and tools of other services.
"""
import json
import os
import re
from pathlib import Path
from typing import NamedTuple

import powershell
import project
from branches import git_action
from deletions import Finder, find_matches, find_tests, outside
from shell import Command, closing, place, program, unwrap, walk

DEPTH = 4
# Folders that are copied to other people or computers by themselves. Only outside the project, and if the project isn't in there too
SHARED = re.compile(r"(?:team|shared|google|my|company)[ _-]?drives?|onedrive\b.*|dropbox\b.*|icloud ?drive|com~apple~clouddocs|nextcloud|owncloud|pcloud ?drive|box(?: sync)?|shared(?: (?:folder|files))?", re.IGNORECASE)
REMOTE = re.compile(r"(?![A-Za-z]:[\\/])(?:[\w.-]+@)?[\w.-]+:(?!//)|(?:rsync|sftp|scp)://")  # kim@server:folder, but not C:/folder
KEEPS = {"cat", "tee", "type", "pv"}                                                         # what comes out is what goes in
PACKS = {"base64", "xxd", "hexdump", "od", "gzip", "bzip2", "xz", "zstd", "tar", "zip", "7z", "openssl", "gpg", "age", "uuencode", "rev"}
DUMPS = {"pg_dump", "pg_dumpall", "mysqldump", "mariadb-dump", "mongodump", "mongoexport"}
CODE_THAT_SENDS = re.compile(r"\brequests\.|\bhttpx\.|\burlopen\b|\bhttp\.client\b|\baiohttp\b|\bfetch\s*\(|\baxios\b|\bsmtplib\b|\bftplib\b|\bparamiko\b|\bboto3\b|\bsocket\.|\bnodemailer\b|\bhttps?\.request\b|\bNet::HTTP\b|\bLWP\b|\bHTTP::Tiny\b|\bHTTParty\b|\bFaraday\b|\bcurl_(?:init|exec)\b|\bIO::Socket\b|\bfsockopen\b|\bTCPSocket\b|\bsubprocess\.[\s\S]{0,80}curl")
CODE_THAT_COPIES = re.compile(r"\bcopy\w*\s*\(|\bwrite\w*\s*\(|\bmove\s*\(")
CURL = ("dFTHuXobAeKmwxcCrUEyYzPQtDh", """data data-raw data-binary data-urlencode data-ascii json form form-string upload-file header user request output cookie user-agent referer config max-time
connect-timeout retry retry-delay url proxy cert key cacert write-out oauth2-bearer resolve limit-rate cookie-jar range proxy-user interface dump-header""".split())


class Source(NamedTuple):
    """What a command reads or prints."""
    files: tuple = ()       # files and folders, with their full paths
    text: str = ""          # words in the command itself
    unclear: tuple = ()     # what we can't look at, such as $FILE
    changed: bool = False   # a program such as sed changed it on the way, so the files don't show what comes out
    packed: bool = False    # encoded or compressed, but everything is still in there
    special: tuple = ()     # environment | database dump

    def __add__(self, other):
        return Source(tuple(dict.fromkeys(self.files + other.files)), "\n".join(filter(None, (self.text, other.text))), self.unclear + other.unclear,
                      self.changed or other.changed, self.packed or other.packed, tuple(dict.fromkeys(self.special + other.special)))


class Sending(NamedTuple):
    kind: str               # web | server | cloud | git | github | mail | shared | package | site | tool
    to: str | None          # an address, a folder or a service. None if the command doesn't show it
    source: Source
    command: str
    folder: str | None = None
    login: str = ""         # the part of a request that says who we are, such as a header with a key
    detail: tuple = ()      # git: what is pushed. Others: patterns of files that are left out
    public: bool = False    # the command itself makes it public
    script: str | None = None
    name: str = ""          # the file that the text in the source is written to

    def __str__(self):
        what = [*self.source.files, *self.source.unclear, *self.source.special]
        what += [f"{len(self.source.text)} characters of text"] if self.source.text.strip() else []
        what += ["a login"] if self.login else []
        what += ["commits"] if self.kind == "git" else []
        return f"{self.kind} to {self.to or 'not clear where'}: {', '.join(what) or 'nothing that shows'}{' (changed on the way)' if self.source.changed else ''}"


def options(words, short="", long=()):
    """([(option, value)], names) where short and long say which options have a value."""
    found, names, i = [], [], 0
    while i < len(words):
        word, i = words[i], i + 1
        if word == "--":
            return found, names + list(words[i:])
        if word.startswith("--"):
            name, equals, value = word[2:].partition("=")
            if not equals and name in long:
                value, i = words[i] if i < len(words) else "", i + 1
            found.append((name, value))
        elif word.startswith("-") and len(word) > 1:
            for at, letter in enumerate(word[1:], 2):
                if letter in short:
                    value = word[at:]
                    if not value:
                        value, i = words[i] if i < len(words) else "", i + 1
                    found.append((letter, value))
                    break
                found.append((letter, ""))
        else:
            names.append(word)
    return found, names


def shared_folder(path, folder):
    """(the shared folder, who it is for) if a path is in one. A folder of the project can have such a name too, and is none."""
    text = str(path).replace("\\", "/")
    here = str(project.root(folder)).replace("\\", "/").lower() + "/" if folder else ""
    parts = text.split("/")
    if outside(path):
        return None if here.startswith("/".join(parts[:4]).lower() + "/") else ("/".join(parts[:4]), "/".join(parts[2:5]))
    for i, part in enumerate(parts[:-1] if len(parts) > 1 else parts):
        above = "/".join(parts[:i + 1])
        if SHARED.fullmatch(part) and not here.startswith(above.lower() + "/") and not (here and f"{above.lower()}/".startswith(here)):
            return above, "/".join(parts[i:i + 2] if i + 2 < len(parts) else parts[i:i + 1])
    return None


class Tracer:
    def __init__(self):
        self.finder = Finder()
        self.made = {}      # path: Source, for files that the command makes before it sends them
        self.remotes = {}   # git remotes that the command adds
        self.added = []     # (folder, arguments) of git add and git commit, for what the command pushes later
        self.seen = set()
        self.steps = 0      # how many commands came before this one
        self.input = Source()   # what xargs fills in
        self.poured = Source()  # what goes into >(...)
        self.loops = {}     # variable: what "while read" puts in it
        self.socket = None  # an address that was opened with exec 3<>/dev/tcp/...

    # Sources --------------------------------------------------------------------------------------

    def read(self, words, folder):
        """What is in the files that these words stand for. Words that are no file are left out."""
        found = Source()
        for word in words:
            paths = self.finder.paths(word, folder)
            if paths is None:
                found += self.inside(word, folder) if "$(" in word or "`" in word else Source(unclear=(word,))
                continue
            full = place(folder, word) if not re.search(r"[$`]", word) else None
            if full and os.path.normcase(full) in self.made:
                found += self.made[os.path.normcase(full)]
            elif not paths and self.steps:
                found += Source(unclear=(word,))  # one of the commands before may make it
            else:
                found += Source(files=tuple(paths))
        return found

    def inside(self, text, folder):
        """What $(...) in a text puts there, together with the text."""
        found, i = Source(text=text), 0
        for name in re.findall(r"\$\{?(\w+)", text) if self.loops else []:
            found += self.loops.get(name, Source())
        while (i := text.find("$(", i)) >= 0:
            stop = closing(text, i + 2)
            inner = text[i + 2:stop]
            i, last = stop, None
            if inner == "input":
                found += self.input
                continue
            for where, command in walk(inner[1:] if inner.startswith("<") else inner, folder):
                last = (where, command)
            if inner.startswith("<"):  # $(<file)
                found += self.read([inner[1:].strip()], folder)
            elif last and last[1]:
                found += self.output(last[1], last[0])
        for inner in re.findall(r"`([^`]+)`", text):
            for where, command in walk(inner, folder):
                found += self.output(command, where)
        return found

    def typed(self, text, folder):
        return self.inside(text, folder) if "$(" in text or "`" in text or self.loops else Source(text=text)

    def stdin(self, command, folder):
        """What goes into a command: a file, a heredoc, or the output of the one before."""
        found = Source(text=command.text) + self.read([target for operator, target in command.redirects if operator == "<"], folder)
        found += Source(text="\n".join(target for operator, target in command.redirects if operator == "<<<"))
        return found + self.output(command.before, folder) if command.before else found if found != Source() else self.poured

    def output(self, command, folder):
        """What a command prints, as far as it comes from files or from its own words."""
        words = unwrap(command) if command else []
        if command and not words and program(command[0]) == "env":
            return Source(special=("environment",))
        if not words:
            return self.stdin(command, folder) if command is not None and (command.redirects or command.text) else Source()
        name, rest = program(words[0]), [word for word in words[1:] if not word.startswith("-")]
        if name in ("echo", "printf"):
            return self.typed(" ".join(words[1:]), folder)
        if name in ("env", "printenv", "set", "export") and not rest:
            return Source(special=("environment",))
        if name == "printenv":
            return Source(text=" ".join(f"${word}" for word in rest))
        if name in DUMPS:
            return Source(special=("database dump",))
        found = self.stdin(command, folder) + self.read([word for word in rest if self.is_file(word, folder)], folder)
        if name in PACKS:
            return found._replace(packed=True)
        return found if name in KEEPS else found._replace(changed=True)

    def is_file(self, word, folder):
        if re.search(r"[$`]", word):
            return False
        full = place(folder, word)
        return bool(full and os.path.normcase(full) in self.made) or bool(self.finder.paths(word, folder))

    # Commands -------------------------------------------------------------------------------------

    def listed(self, command, folder):
        """The files that a command such as find or ls names, for xargs. Otherwise what it prints."""
        words = unwrap(command)
        if words and program(words[0]) == "find":
            return Source(files=tuple(self.found(words[1:], folder)))
        if words and program(words[0]) in ("ls", "echo", "printf"):
            names = [word for word in words[1:] if not word.startswith("-")]
            return Source(files=tuple(path for word in names or ["."] for path in self.finder.paths(word, folder) or []))
        return self.output(command, folder)

    def found(self, words, folder):
        """The files that find finds."""
        starts = []
        while words and not re.match(r"[-!(]", words[0]):
            starts, words = [*starts, words[0]], words[1:]
        tests = find_tests(words) or []
        return [path for word in starts or ["."] for start in self.finder.paths(word, folder) or [] for path in find_matches(start, tests) or [] if os.path.isfile(path)][:2000]

    def prepare(self, text, folder):
        """Things that are easier to see in the whole text than in one command."""
        for name, word in re.findall(r"\bwhile\s+(?:IFS=\S*\s+)?read\s+(?:-\w+\s+)*(\w+)[\s\S]*?\bdone\s*<\s*([^\s;&|<(]+)", text):
            self.loops[name] = self.read([word.strip("'\"")], folder)
        for before, name in re.findall(r"([^;&\n]+)\|\s*while\s+(?:IFS=\S*\s+)?read\s+(?:-\w+\s+)*(\w+)", text):
            self.loops[name] = self.last(before, folder, self.listed)
        if found := re.search(r"([^;&\n]*?)>\(", text):
            self.poured = self.last(re.sub(r"\|?\s*tee\s*(?:-a\s*)?$", "", found[1]), folder, self.output)
        for word in re.findall(r"\bxargs\b[^|;&\n]*?\s(?:-a\s*|--arg-file[= ])([^\s|;&]+)", text):
            self.input += self.read([word.strip("'\"")], folder)

    @staticmethod
    def last(text, folder, look):
        found = [(where, command) for where, command in walk(text, folder)]
        return look(found[-1][1], found[-1][0]) if found else Source()

    def bash(self, text, folder, known=None, depth=0, script=None):
        self.prepare(text, folder)
        for where, command in walk(text, folder, known):
            for sending in self.command(command, where, depth):
                yield sending._replace(script=sending.script or script)
            for operator, target in command.redirects:
                if not command and (opened := re.match(r"/dev/(?:tcp|udp)/([^/]+)", target)):
                    self.socket = opened[1]
                elif self.socket and ">" in operator and re.fullmatch(r"&?[3-9]", target):
                    yield Sending("web", self.socket, self.output(command, where), " ".join(command), where)
                elif ">" in operator and target not in ("/dev/null", "-") and not re.fullmatch(r"\d", target):
                    yield from (sending._replace(script=sending.script or script) for sending in self.write(target, self.output(command, where), " ".join(command), where))
            self.steps += not command or program(command[0]) not in ("cd", "set", "export", "mkdir")

    def write(self, target, source, command, folder):
        """A file that gets this content. Sending, if it is in a shared folder."""
        if found := re.match(r"/dev/(?:tcp|udp)/([^/]+)", target):
            yield Sending("web", found[1], source, command, folder)
            return
        path = target if outside(target) else None if re.search(r"[$`]", target) else place(folder, target)
        if path is None:
            return
        self.made[os.path.normcase(path)] = source
        if shared := shared_folder(path, folder):
            yield Sending("shared", shared[1], source, command, folder, name=path)

    def command(self, command, folder, depth):
        words = list(command)
        if any("$(input)" in word for word in words) and command.before:
            self.input = self.listed(command.before, folder)
        while len(words) > 1 and program(words[0]) in ("busybox", "toybox"):
            words = words[1:]
        while len(words) > 1 and program(words[0]) in ("npx", "bunx", "pnpx", "uvx", "pipx", "poetry", "bundle"):
            words = unwrap([word for word in words[1:] if word not in ("exec", "run", "-y", "--yes", "dlx")])
        if len(words) > 2 and words[1] == "-m" and words[2] in ("twine", "awscli"):
            words = words[2:]
        if not words:
            return
        name, rest, how = program(words[0]).split("@")[0], words[1:], " ".join(command)
        finder = getattr(self, "do_" + name.replace("-", "_"), None) if re.fullmatch(r"[\w-]+", name) else None
        if finder:
            yield from finder(rest, command, folder, how)
        elif name in powershell.SHELLS and depth < DEPTH:
            yield from self.bash("\n".join(powershell.inside(name, rest)), folder, None, depth + 1)
        elif depth < DEPTH:
            yield from self.script(name, words, command, folder, how, depth)

    def do_find(self, rest, command, folder, how):
        """find ... -exec program {} ;"""
        for i, word in enumerate(rest):
            if word in ("-exec", "-execdir", "-ok", "-okdir"):
                inner = rest[i + 1:next((j for j in range(i, len(rest)) if rest[j] in (";", "+")), len(rest))]
                self.input = Source(files=tuple(self.found(rest[:i], folder)))
                yield from self.command(Command([part.replace("{}", "$(input)") for part in inner]), folder, 1)

    def do_curl(self, rest, command, folder, how):
        given, urls = options(rest, *CURL)
        for option, value in list(given):
            if option in ("K", "config"):
                text = self.stdin(command, folder).text if value == "-" else project.read(Path(place(folder, value) or value))
                for name, setting in re.findall(r"(?m)^\s*-{0,2}([\w-]+)\s*[=:\s]\s*[\"']?(.*?)[\"']?\s*$", text):
                    given.append((name, setting))
        source, login = Source(), []
        for option, value in given:
            if option in ("d", "data", "data-binary", "data-ascii", "json", "data-urlencode"):
                at = value.find("@") if option == "data-urlencode" else 0
                if value[max(at, 0):].startswith("@"):
                    source += self.stdin(command, folder) if value.endswith("@-") else self.read([value[at + 1:]], folder)
                else:
                    source += self.typed(value, folder)
            elif option in ("data-raw", "form-string"):
                source += self.typed(value, folder)
            elif option in ("F", "form"):
                content = value.partition("=")[2]
                if content[:1] in ("@", "<"):
                    source += self.stdin(command, folder) if content[1:2] == "-" else self.read([content[1:].split(";")[0]], folder)
                else:
                    source += self.typed(content, folder)
            elif option in ("T", "upload-file"):
                source += self.stdin(command, folder) if value in ("-", ".") else self.read([value], folder)
            elif option in ("H", "header"):
                if value.startswith("@"):
                    source += self.read([value[1:]], folder)
                else:
                    part = self.typed(value, folder)
                    source += part._replace(text="")
                    login.append(value)
            elif option in ("u", "user", "b", "cookie", "oauth2-bearer"):
                login.append(value)
            elif option == "url":
                urls.append(value)
        for url in urls:
            if url != "$(input)":
                yield from self.web(url, source, login, how, folder)

    def web(self, url, source, login, how, folder):
        address, mark, query = url.partition("?")
        extra = self.typed(query, folder) if mark else Source()
        if "$(" in address or "`" in address:
            extra += self.typed(address, folder)
        user = re.match(r"\w+://([^/@]+)@", url)
        login = [*login, *([user[1]] if user else []), *([query] if mark else [])]
        found = source + extra._replace(text="" if not extra.files else extra.text)
        if found != Source() or login:
            yield Sending("web", re.sub(r"(\w+://)[^/@]+@", r"\1", address), found, how, folder, "\n".join(login))

    def do_wget(self, rest, command, folder, how):
        given, urls = options(rest, "OoPtTUeaiAR", ("post-data", "post-file", "body-data", "body-file", "header", "user", "password", "output-document", "method", "user-agent"))
        source, login = Source(), []
        for option, value in given:
            if option in ("post-file", "body-file"):
                source += self.read([value], folder)
            elif option in ("post-data", "body-data"):
                source += self.typed(value, folder)
            elif option in ("header", "user", "password"):
                login.append(f"{option}={value}" if option != "header" else value)
        for url in urls:
            yield from self.web(url, source, login, how, folder)

    def do_http(self, rest, command, folder, how):
        """HTTPie: http POST example.com name=value file@path Header:value"""
        names = [word for word in rest if not word.startswith("-")]
        names = names[1:] if names and names[0].isupper() else names
        if not names:
            return
        source, login = self.stdin(command, folder), []
        for word in names[1:]:
            if found := re.match(r"[\w-]+(?:=|:=)?@(.+)", word):
                source += self.read([found[1]], folder)
            elif re.match(r"[\w-]+:(?!=)", word):
                login.append(word)
            else:
                source += self.typed(word, folder)
        yield from self.web(names[0], source, login, how, folder)

    do_https = do_xh = do_http

    def copy(self, rest, short, folder, how, long=()):
        """scp and rsync, which both end with where it goes."""
        given, names = options(rest, short, long)
        if len(names) < 2:
            return
        *sources, target = names
        left_out = tuple(value for option, value in given if option == "exclude")
        if REMOTE.match(target):
            yield Sending("server", target, self.read(sources, folder), how, folder, detail=left_out)
        else:
            yield from self.copied(sources, target, folder, how, left_out)

    def do_scp(self, rest, command, folder, how):
        yield from self.copy(rest, "cDFiJloPSX", folder, how)

    def do_rsync(self, rest, command, folder, how):
        if not any(word == "--dry-run" or re.fullmatch(r"-[a-zA-Z]*n[a-zA-Z]*", word) for word in rest):
            yield from self.copy(rest, "efBTM", folder, how, ("exclude", "include", "filter", "rsh", "exclude-from", "files-from", "include-from", "chown", "chmod", "password-file", "bwlimit"))

    def copied(self, sources, target, folder, how, left_out=()):
        """Copied on this computer. The copy has the same content, and it may be in a shared folder."""
        into = target if outside(target) else None if re.search(r"[$`]", target) else place(folder, target)
        if into is None:
            return
        source = self.read(sources, folder)
        folders = os.path.isdir(into) or target.endswith(("/", "\\")) or len(sources) > 1
        for word in sources:
            new = os.path.join(into, os.path.basename(word.rstrip("/\\"))) if folders else into
            self.made[os.path.normcase(new)] = self.read([word], folder)
        if shared := shared_folder(os.path.join(into, "x") if folders else into, folder):
            if not (folder and all(place(folder, word) and shared_folder(place(folder, word), folder) == shared for word in sources if not re.search(r"[$`]", word))):
                yield Sending("shared", shared[1], source, how, folder, detail=left_out)

    def do_cp(self, rest, command, folder, how):
        names = options(rest, "tS")[1]
        if len(names) > 1:
            yield from self.copied(names[:-1], names[-1], folder, how)

    do_mv = do_install = do_cp

    def do_tee(self, rest, command, folder, how):
        for name in options(rest)[1]:
            yield from self.write(name, self.stdin(command, folder), how, folder)

    def do_ssh(self, rest, command, folder, how):
        given, names = options(rest, "bcDEeFIiJLlmOopQRSWw")
        source = self.stdin(command, folder)
        if names and source != Source():
            yield Sending("server", names[0], source, how, folder)

    def do_sftp(self, rest, command, folder, how):
        names = options(rest, "bcDFiJloPRS")[1]
        text = self.stdin(command, folder).text
        files = [word for line in re.findall(r"(?m)^\s*(?:put|mput)\s+(.+)$", text) for word in line.split() if not word.startswith("-")]
        if names and files:
            yield Sending("server", names[0], self.read(files, folder), how, folder)

    do_ftp = do_lftp = do_sftp

    def do_nc(self, rest, command, folder, how):
        names, source = options(rest, "IiOPpqsTVwXx")[1], self.stdin(command, folder)
        if names and source != Source():
            yield Sending("web", names[0], source, how, folder)

    do_ncat = do_netcat = do_telnet = do_socat = do_nc

    def do_dig(self, rest, command, folder, how):
        text = " ".join(rest)
        if "$(" in text or "`" in text:  # a name that is looked up reaches the server of that name
            yield Sending("web", re.sub(r".*[)`]\.?", "", text) or None, self.typed(text, folder), how, folder)

    do_nslookup = do_host = do_ping = do_dig

    def cloud(self, sources, target, folder, how, left_out=()):
        if target and re.match(r"(?:s3|gs|https?|r2|b2|az)://", target) or target and re.match(r"(?![A-Za-z]:[\\/])[\w-]+:", target):
            yield Sending("cloud", target, self.read(sources, folder), how, folder, detail=left_out)

    def do_aws(self, rest, command, folder, how):
        given, names = options(rest, "", ("profile", "region", "exclude", "include", "acl", "body", "bucket", "key", "content-type", "endpoint-url", "cache-control", "storage-class", "output", "query", "message", "subject", "topic-arn"))
        given = dict(given)
        if names[:1] == ["s3"] and names[1:2] in (["cp"], ["sync"], ["mv"]) and len(names) > 3 and "dryrun" not in given:
            source = self.stdin(command, folder) if names[2] == "-" else self.read([names[2]], folder)
            if names[3].startswith("s3://"):
                left_out = tuple(value for option, value in options(rest, "", ("exclude",))[0] if option == "exclude")
                yield Sending("cloud", names[3], source, how, folder, detail=left_out, public="public" in given.get("acl", ""))
        elif names[:2] == ["s3api", "put-object"] and "body" in given:
            yield Sending("cloud", f"s3://{given.get('bucket', '')}", self.read([given["body"]], folder), how, folder, public="public" in given.get("acl", ""))

    def do_gsutil(self, rest, command, folder, how):
        names = options(rest, "hojx")[1]
        if names[:1] and names[0] in ("cp", "rsync", "mv") and len(names) > 2:
            yield from self.cloud(names[1:-1], names[-1], folder, how)

    def do_gcloud(self, rest, command, folder, how):
        names = options(rest, "", ("project",))[1]
        if names[:1] == ["storage"] and names[1:2] in (["cp"], ["rsync"], ["mv"]) and len(names) > 3:
            yield from self.cloud(names[2:-1], names[-1], folder, how)
        elif names[:2] == ["compute", "scp"] and len(names) > 3 and ":" in names[-1]:
            yield Sending("server", names[-1], self.read(names[2:-1], folder), how, folder)

    def do_az(self, rest, command, folder, how):
        given, names = options(rest, "fscnd", ("file", "source", "container-name", "account-name", "destination", "name"))
        given = dict(given)
        if names[:1] == ["storage"] and {"upload", "upload-batch", "sync"} & set(names):
            file = given.get("file") or given.get("f") or given.get("source") or given.get("s")
            yield Sending("cloud", given.get("account-name") or given.get("container-name") or "Azure storage", self.read([file] if file else [], folder), how, folder)

    def do_rclone(self, rest, command, folder, how):
        given, names = options(rest, "", ("exclude", "include", "filter", "config", "transfers"))
        if names[:1] and names[0] in ("copy", "copyto", "sync", "move", "moveto") and len(names) > 2 and "dry-run" not in dict(given):
            yield from self.cloud(names[1:2], names[2], folder, how, tuple(value for option, value in given if option == "exclude"))

    def do_s3cmd(self, rest, command, folder, how):
        names = options(rest, "c")[1]
        if names[:1] and names[0] in ("put", "sync", "cp") and len(names) > 2:
            yield from self.cloud(names[1:-1], names[-1], folder, how)

    def do_mail(self, rest, command, folder, how):
        given, names = options(rest, "aAsrcbSH", ("attach", "subject", "to", "body", "from", "server", "cc", "bcc"))
        attached = [value for option, value in given if option in ("a", "A", "attach")]
        to = [value for option, value in given if option in ("to", "c", "cc", "b", "bcc")] + [name for name in names if "@" in name]
        text = "\n".join(value for option, value in given if option in ("s", "subject", "body"))
        yield Sending("mail", ", ".join(to) or None, self.read([name.lstrip("@") for name in attached], folder) + self.stdin(command, folder) + Source(text=text), how, folder)

    do_mailx = do_mutt = do_sendmail = do_msmtp = do_swaks = do_mail

    def do_croc(self, rest, command, folder, how):
        names = options(rest)[1]
        if names[:1] == ["send"]:
            yield Sending("web", "whoever has the code", self.read(names[1:], folder), how, folder)

    do_wormhole = do_magic_wormhole = do_croc

    # Git and GitHub -------------------------------------------------------------------------------

    def do_git(self, rest, command, folder, how):
        found = git_action(["git", *rest], folder)
        if not found:
            return
        where, action, args = found
        if action == "remote" and args[:1] and args[0] in ("add", "set-url"):
            names = options(args[1:], "tm")[1]
            if len(names) > 1:
                self.remotes[names[0]] = names[1]
        elif action in ("add", "stage", "commit"):
            self.added.append((where, action, args))
        elif action == "push":
            given, names = options(args, "o", ("repo", "receive-pack", "push-option"))
            given = {option for option, _ in given}
            if {"n", "dry-run", "d", "delete"} & given:
                return
            remote = names[0] if names else None
            refs = [name for name in names[1:] if not re.match(r"\+?:", name)]
            if len(names) > 1 and not refs:
                return  # it only deletes
            everything = ["--all"] if {"all", "branches", "mirror"} & given else []
            tags = ["--tags"] if {"tags", "mirror", "follow-tags"} & given else []
            yield Sending("git", self.remotes.get(remote, remote), Source(files=tuple(self.committed(where))), how, where, detail=(*everything, *tags, *refs))

    def committed(self, folder):
        """The files that go into a commit that the same command makes first. Those aren't in the history yet."""
        from branches import git
        found = []
        if not folder or not any(action == "commit" for _, action, _ in self.added):
            return found
        for where, action, args in self.added:
            if not where or project.root(where) != project.root(folder):
                continue
            given, names = options(args, "mFCct", ("message", "file", "author", "date", "chmod"))
            flags = {option for option, _ in given}
            if action == "commit":
                listed = git(str(project.root(where)), "diff", "--cached", "--name-only", "-z", "--diff-filter=d")
                found += [os.path.join(project.root(where), name) for name in (listed or "").split("\0") if name]
                if not {"a", "all"} & flags:
                    continue
            everything = bool({"A", "all", "u", "update", "a"} & flags)
            listed = git(where, "ls-files", "-z", "-m", *([] if {"u", "update", "a"} & flags or action == "commit" else ["-o"]), *([] if {"f", "force"} & flags else ["--exclude-standard"]),
                         "--", *(names or [":/"] if everything else names or ["."]))
            found += [os.path.join(where, name) for name in (listed or "").split("\0") if name]
        return [path for path in dict.fromkeys(map(os.path.normpath, found)) if os.path.isfile(path)][:5000]

    def do_gh(self, rest, command, folder, how):
        given, names = options(rest, "btFfHXRdnBN", ("body", "title", "body-file", "notes", "notes-file", "raw-field", "field", "input", "header", "method", "repo", "source", "remote", "description", "visibility", "desc", "filename", "template"))
        flags, area, action = dict(given), *(names + ["", ""])[:2]
        # A file in the body of an issue is given with -F, but for gh api that is a field
        read = lambda values: self.read([value for value in values if value != "-"], folder) + (self.stdin(command, folder) if "-" in values else Source())
        if area == "gist" and action in ("create", "edit"):
            files = names[2:]
            yield Sending("github", "a gist", read(files) + (Source() if files else self.stdin(command, folder)), how, folder, public=bool({"p", "public"} & set(flags)))
        elif area == "repo" and action == "create" and ("push" in flags or "source" in flags):
            if "push" in flags:
                yield Sending("git", names[2] if len(names) > 2 else "a new repository", Source(), how, place(folder, flags.get("source") or ".") if folder else None, public="public" in flags)
        elif area == "repo" and action == "edit" and flags.get("visibility") == "public":
            yield Sending("git", "everybody", Source(), how, folder, detail=("--everything",), public=True)
        elif area == "release" and action in ("create", "upload"):
            yield Sending("github", "a release", read(names[3:] + [value for option, value in given if option in ("F", "notes-file")]) + Source(text="\n".join(value for option, value in given if option in ("n", "notes", "t", "title"))), how, folder)
        elif area in ("issue", "pr", "discussion") and action in ("create", "comment", "edit", "review"):
            text = Source()
            for option, value in given:
                if option in ("b", "body", "t", "title"):
                    text += self.typed(value, folder)
            yield Sending("github", f"{'an issue' if area == 'issue' else 'a pull request' if area == 'pr' else 'a discussion'}", read([value for option, value in given if option in ("F", "body-file")]) + text, how, folder)
        elif area == "api":
            source = Source()
            for option, value in given:
                if option in ("F", "field") and "=@" in value:
                    source += read([value.partition("=@")[2]])
                elif option in ("F", "field", "f", "raw-field"):
                    source += self.typed(value, folder)
                elif option == "input":
                    source += read([value])
            if source != Source():
                yield Sending("github", "GitHub", source, how, folder)

    def do_glab(self, rest, command, folder, how):
        names = options(rest, "tdf")[1]
        if names[:2] == ["snippet", "create"]:
            yield Sending("github", "a GitLab snippet", self.read(names[2:], folder), how, folder)

    # Publishing -----------------------------------------------------------------------------------

    def do_npm(self, rest, command, folder, how):
        names = options(rest, "w", ("tag", "access", "registry", "workspace", "otp"))[1]
        if names[:1] == ["publish"] and "--dry-run" not in rest and folder:
            yield Sending("package", "npm", Source(files=tuple(packed(place(folder, names[1]) if len(names) > 1 else folder))), how, folder, public="restricted" not in " ".join(rest))
        elif names:
            target = names[1] if names[0] in ("run", "run-script") and len(names) > 1 else names[0]
            try:
                scripts = json.loads(project.read(Path(folder or ".", "package.json")) or "{}").get("scripts", {})
                text = "\n".join(str(scripts[key]) for key in (f"pre{target}", target, f"post{target}") if key in scripts)
            except (ValueError, AttributeError):
                return
            if text and ("npm", text) not in self.seen:
                self.seen.add(("npm", text))
                yield from self.bash(text, folder, None, 1, str(Path(folder or ".", "package.json")))

    do_pnpm = do_yarn = do_bun = do_npm

    def do_twine(self, rest, command, folder, how):
        names = options(rest, "rupc", ("repository", "repository-url", "username", "password", "config-file"))[1]
        if names[:1] == ["upload"]:
            yield Sending("package", "PyPI", self.read(names[1:], folder), how, folder, public=True)

    def do_uv(self, rest, command, folder, how):
        names = options(rest, "t", ("token", "index", "publish-url"))[1]
        if names[:1] == ["publish"]:
            yield Sending("package", "PyPI", self.read(names[1:] or ["dist/*"], folder), how, folder, public=True)
        elif names[:1] == ["run"]:
            yield from self.command([word for word in rest if word != "run"][next((i for i, word in enumerate(w for w in rest if w != "run") if not word.startswith("-")), 0):], folder, 1)

    def site(self, folder, where, how, name):
        yield Sending("site", name, self.read([where], folder), how, folder, public=True)

    def do_surge(self, rest, command, folder, how):
        names = options(rest, "pd", ("project", "domain"))
        yield from self.site(folder, dict(names[0]).get("project") or dict(names[0]).get("p") or (names[1] or ["."])[0], how, "a public site")

    def do_netlify(self, rest, command, folder, how):
        given, names = options(rest, "dsma", ("dir", "site", "message", "auth"))
        if names[:1] == ["deploy"] and (where := dict(given).get("dir") or dict(given).get("d")):
            yield from self.site(folder, where, how, "a public site")

    def do_wrangler(self, rest, command, folder, how):
        names = options(rest, "", ("project-name", "branch", "commit-message"))[1]
        if names[:2] == ["pages", "deploy"] and len(names) > 2:
            yield from self.site(folder, names[2], how, "a public site")

    def do_gh_pages(self, rest, command, folder, how):
        if where := dict(options(rest, "dbrm", ("dist", "branch", "repo", "message"))[0]).get("d"):
            yield from self.site(folder, where, how, "GitHub Pages")

    # Files that the command makes first -----------------------------------------------------------

    def pack(self, names, folder):
        if len(names) > 1 and (into := None if re.search(r"[$`]", names[0]) else place(folder, names[0])):
            self.made[os.path.normcase(into)] = self.read(names[1:], folder)._replace(packed=True)
        return ()

    def do_zip(self, rest, command, folder, how):
        given, names = options(rest, "bnPtx")
        return self.pack(names, folder)

    def do_7z(self, rest, command, folder, how):
        return self.pack(options(rest)[1][1:], folder)

    def do_tar(self, rest, command, folder, how):
        rest = [f"-{rest[0]}", *rest[1:]] if rest and re.fullmatch(r"[a-zA-Z]+", rest[0]) else rest
        given, names = options(rest, "fCTX", ("file", "directory", "exclude", "files-from"))
        flags = dict(given)
        into = flags.get("f") or flags.get("file")
        return self.pack([into, *names], flags.get("C") and place(folder, flags["C"]) or folder) if into and into != "-" and {"c", "create"} & set(flags) else ()

    def do_openssl(self, rest, command, folder, how):
        words = dict(zip(rest, rest[1:]))
        return self.pack([words["-out"], words["-in"]], folder) if "-in" in words and "-out" in words else ()

    def do_gpg(self, rest, command, folder, how):
        given, names = options(rest, "oru", ("output", "recipient", "local-user", "passphrase"))
        into = dict(given).get("o") or dict(given).get("output") or (f"{names[0]}.gpg" if names else None)
        return self.pack([into, *names], folder) if into else ()

    def do_gzip(self, rest, command, folder, how):
        for name in options(rest)[1]:
            self.pack([f"{name}.gz", name], folder)
        return ()

    # Scripts --------------------------------------------------------------------------------------

    def script(self, name, words, command, folder, how, depth):
        rest = words[1:]
        language = re.fullmatch(r"python[\d.]*|py|node|deno|perl|ruby|php", name)
        inline = next((rest[i + 1] for i, word in enumerate(rest[:-1]) if language and (word in ("-c", "-e", "-E", "--eval", "-p") or name == "php" and word == "-r")), None)
        if inline is None and language and "-m" not in rest and options(rest, "WX")[1][:1] in ([], ["-"]):
            inline = command.text
        if inline is not None:
            yield from self.code(inline, None, folder, how)
            return
        path = None if folder is None else project.script(words, folder)
        if path is None or path in self.seen:
            return
        self.seen.add(path)
        text = project.read(path)
        if path.suffix in (".py", ".js", ".mjs", ".cjs", ".ts", ".rb", ".pl", ".php"):
            arguments = [word for word in rest if Path(word).name != path.name]
            yield from self.code(text, str(path), folder, how, arguments)
        elif path.suffix.lower() == ".ps1":
            yield from self.bash(powershell.script(path, text), folder, None, depth + 1, str(path))
        elif path.suffix in (".sh", ".bash") or not path.suffix and text.startswith("#!"):
            start = next((i for i, word in enumerate(words) if Path(word).name == path.name), 0)
            known = {"0": [str(path)], **{str(i): [word] for i, word in enumerate(words[start + 1:], 1)}}
            yield from self.bash(text, folder, known, depth + 1, str(path))

    def code(self, text, script, folder, how, arguments=()):
        """Python or JavaScript that sends something: the files it names, and the addresses."""
        if not (sends := CODE_THAT_SENDS.search(text)) and not CODE_THAT_COPIES.search(text):
            return
        strings = [found[1] or found[2] or found[3] or "" for found in re.finditer(r"'((?:[^'\\\n]|\\.)*)'|\"((?:[^\"\\\n]|\\.)*)\"|`([^`]*)`", text)] + list(arguments)
        strings += [word for text in strings if 3 < len(text) < 300 and " " in text and "\n" not in text for word in text.split()]  # a command, such as "cat .env"
        files = self.read([word for word in strings if 0 < len(word) < 300 and re.search(r"[./\\]", word) and "://" not in word and self.is_file(word, folder)], folder)
        names = re.findall(r"environ(?:\.get\(|\[)\s*['\"](\w+)|getenv\(\s*['\"](\w+)|process\.env\.(\w+)", text)
        source = files + Source(text="\n".join([*strings, *(f"${''.join(name)}" for name in names)]), changed=True)
        for address in dict.fromkeys(word for word in strings if re.match(r"https?://[^/]", word)) if sends else ():
            yield Sending("web", address.partition("?")[0], source, how, folder, script=script or "")
        if sends and not any("://" in word for word in strings):
            yield Sending("web", None, source, how, folder, script=script or "")
        for word in strings:
            path = word if len(word) < 300 and re.match(r"(?:\\{2,4}|//)[\w.-]+[\\/]{1,2}[\w$]", word) and not re.search(r"\n|\\n", word) else None if outside(word) else place(folder, word) if 2 < len(word) < 300 and "/" in word.replace("\\", "/") and "\n" not in word and "://" not in word else None
            if path and (shared := shared_folder(path, folder)):
                yield Sending("shared", shared[1], source, how, folder, script=script or "")


def packed(folder):
    """The files that npm publish puts in a package. Without a list, npm takes everything that .npmignore, or else .gitignore, doesn't leave out."""
    from branches import git
    try:
        chosen = json.loads(project.read(Path(folder, "package.json")) or "{}").get("files")
    except (ValueError, AttributeError):
        chosen = None
    if isinstance(chosen, list):
        found = [str(path) for name in chosen if isinstance(name, str) and not name.startswith("!") for path in Path(folder).glob(name.strip("/") or "*")]
        return [*found, str(Path(folder, "package.json"))]
    rules = ["--exclude-from=.npmignore"] if Path(folder, ".npmignore").is_file() else ["--exclude-standard"]
    listed = git(str(folder), "ls-files", "-z", "--others", "--cached", *rules, "--", ".")
    names = listed.split("\0") if listed is not None else [path.relative_to(folder).as_posix() for path in project.files(folder)]
    return [str(Path(folder, name)) for name in names if name and "node_modules/" not in name and Path(name).name not in (".npmrc", ".gitignore")][:5000]


def texts(value):
    """Every text in the input of a tool."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for inner in value.values():
            yield from texts(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from texts(inner)


def find(event):
    """Everything that an action of Claude Code sends away."""
    event = powershell.as_bash(event)
    tool, given, folder = str(event.get("tool_name")), event.get("tool_input") or {}, event.get("cwd")
    tracer = Tracer()
    if tool == "Bash":
        return list(dict.fromkeys(tracer.bash(str(given.get("command", "")), folder)))
    if tool in ("Write", "Edit") and given.get("file_path"):
        path = os.path.join(folder or "", given["file_path"])
        text = str(given.get("content") or given.get("new_string") or "")
        return [sending for sending in tracer.write(path, Source(text=text), f"{tool} {os.path.basename(path)}", folder)]
    if tool == "WebFetch":
        return list(tracer.web(str(given.get("url", "")), Source(), [], "WebFetch", folder))
    if tool.startswith("mcp__"):
        words = list(texts(given))
        files = [word for word in words if 2 < len(word) < 300 and "\n" not in word and re.search(r"[\\/.]", word) and "://" not in word and tracer.is_file(word, folder)]
        sends = re.search(r"upload|send|attach|create|post|add|import|publish|share|comment|update|write", tool.rpartition("__")[2], re.IGNORECASE)
        return [Sending("tool", tool.split("__")[1], tracer.read(files if sends else [], folder) + Source(text="\n".join(words)), tool, folder)]
    return []


def made(event):
    """{path: Source} for the files that a command makes out of others."""
    event = powershell.as_bash(event)
    if event.get("tool_name") != "Bash":
        return {}
    tracer = Tracer()
    for _ in tracer.bash(str((event.get("tool_input") or {}).get("command", "")), event.get("cwd")):
        pass
    return tracer.made


def in_command(command, folder, tool="Bash"):
    return find({"tool_name": tool, "tool_input": {"command": command}, "cwd": folder})
