"""Find out what an action opens: who gets in, or gets more rights, than before. This only lists it, and decides nothing.

Nothing is run to find out: the guard reads the command, and compares the files that it changes before and after.
"""
import os
import re
from pathlib import Path

from access import settings, sudo, tunnel
from access.opening import ANYWHERE, WEB, Opening, port
from common import code_reader, powershell, project
from common.git import options_and_names
from common.shell import Command, place, program, walk

DEPTH = 4
RUNNERS = {"npx", "bunx", "pnpx"}
EVERYBODY = re.compile(r"(?:everyone|users|authenticated users|jeder|\*s-1-1-0):?\(?.*[fmw]\)?", re.IGNORECASE)
PUBLIC = re.compile(r"allUsers|allAuthenticatedUsers|public-read(?:-write)?|authenticated-read")
CHMOD_IN_CODE = re.compile(r"chmod(?:Sync)?\([^)\n]*0o?[0-7]?[0-7][0-7][2367]\b")


def value(rest, *names):
    """What follows an option, as in --port 22 or --port=22. None if the option isn't there."""
    for i, word in enumerate(rest):
        name, equals, after = word.partition("=")
        if name.lower() in names:
            return after if equals else rest[i + 1] if i + 1 < len(rest) else ""
    return None


def everyone_writes(mode):
    """Whether chmod lets every account write. With the sticky bit of /tmp, nobody can touch the files of others."""
    if re.fullmatch(r"[0-7]{3,4}", mode):
        return mode[-1] in "2367" and not (len(mode) == 4 and mode[0] in "1357")
    return any(re.fullmatch(r"(?:[ug]*[oa][ugoa]*)?[+=][rxX]*w\w*", part) for part in mode.split(","))


def becomes_root(mode):
    return bool(re.fullmatch(r"[4-7][0-7]{3}|(?:u|a|ug)?\+\w*s\w*", mode))


def to_python(pattern, extended):
    """A pattern of sed. Without -E, brackets and + only have a meaning after a backslash."""
    return pattern if extended else re.sub(r"(\\?)([+?|(){}])", lambda found: found[2] if found[1] else "\\" + found[2], pattern)


def edited(text, script, extended):
    """A text after sed, for s/a/b/ and /a/d. Anything else counts as if the new text was added."""
    for part in re.split(r"[;\n]\s*(?=s\W|/|\d)", script):
        if found := re.fullmatch(r"(?s)\s*s(\W)((?:\\.|(?!\1).)*)\1((?:\\.|(?!\1).)*)\1\w*\s*", part):
            fresh = re.sub(r"\\n", "\n", found[3])

            def put(match):
                return re.sub(r"\\(\d)|\\(.)|(&)", lambda part: (match[int(part[1])] or "") if part[1] else match[0] if part[3] else part[2], fresh)

            try:
                changed = re.sub(to_python(found[2], extended), put, text, flags=re.MULTILINE)
            except (re.error, IndexError):
                changed = text
            text = changed if changed != text else f"{text}\n{fresh}"  # it may not match because we see the file too early
        elif found := re.fullmatch(r"\s*/((?:\\.|[^/])*)/d\s*", part):
            try:
                text = "\n".join(line for line in text.splitlines() if not re.search(found[1], line))
            except re.error:
                continue
        elif found := re.fullmatch(r"(?s)\s*(?:\$|\d+|/(?:\\.|[^/])*/)?\s*[aic]\\?\s*(.*)", part):
            text += "\n" + found[1]
    return text


class Finder:
    def __init__(self, given=""):
        self.given = given  # what is piped into all of it
        self.seen = set()
        self.written = {}  # path: text, for files that an earlier part of the command wrote

    # Files ----------------------------------------------------------------------------------------

    def before(self, path):
        return self.written[path] if path in self.written else project.read(Path(path))

    def into(self, command, folder):
        """The text that goes into a command: from a heredoc, a file or the command before it."""
        files = [path for how, word in command.redirects if how == "<" and (path := place(folder, word))]
        return "\n".join(filter(None, (command.text, *map(self.before, files), self.printed(command.before, folder)))) or self.given

    def printed(self, command, folder):
        """The text that a command prints, as far as it can be read."""
        if command is None:
            return ""
        name = program(command[0]) if command else "cat"
        if name in ("echo", "printf"):
            return " ".join(word for word in command[1:] if word not in ("-e", "-n", "-en")).replace("\\n", "\n")
        if name in ("cat", "tee"):
            names = options_and_names(command[1:])[1] if name == "cat" else []
            return "\n".join(self.before(path) for word in names if (path := place(folder, word))) if names else self.into(command, folder)
        return ""

    def change(self, word, folder, text, adds, source=()):
        path = place(folder, word) or word
        before = self.before(path)
        after = f"{before}\n{text}" if adds else text
        self.written[path] = after
        yield from settings.new(path, before, after)
        if source and os.path.basename(path).startswith("authorized_keys") and program(source[0]) in ("curl", "wget"):
            yield Opening("login", f"lets whoever has the keys from {' '.join(word for word in source[1:] if not word.startswith('-'))} log in", f"login {path} {' '.join(source)}")
        if settings.is_dockerfile(path):
            yield from self.image(before, after)

    def image(self, before, after):
        """What the commands in a Dockerfile open inside of the image."""
        had, now = ({opening.mark: opening for line in re.findall(r"(?im)^[ \t]*(?:RUN|COPY|ADD)[ \t]+(.+)$", re.sub(r"\\\r?\n", " ", text)) for opening in self.layer(line)} for text in (before, after))
        yield from (opening for mark, opening in now.items() if mark not in had)

    def layer(self, line):
        if found := re.match(r"--chmod=(\S+).*?(\S+)\s*$", line):
            yield from self.do_chmod([found[1], found[2]], None)
        yield from Finder().bash(line, None)

    # Commands -------------------------------------------------------------------------------------

    def bash(self, text, folder, known=None, depth=0):
        for where, command in walk(text, folder, known):
            for operator, target in command.redirects:
                if ">" in operator and not operator.endswith("&") and target != "/dev/null":
                    yield from self.change(target, where, self.printed(command, where), ">>" in operator, command)
            if command:
                yield from self.command(command, where, depth)

    def command(self, command, folder, depth):
        words = list(command)
        while len(words) > 1 and (program(words[0]) in RUNNERS or words[0] in ("source", ".")):
            words = [word for word in words[1:] if word not in ("-y", "--yes")]
        name, rest = program(words[0]), words[1:]
        yield from sudo.new_group(words)
        if name == "tee":
            options, names = options_and_names(rest)
            for target in names:
                yield from self.change(target, folder, self.into(command, folder), bool({"-a", "--append"} & set(options)), command.before or ())
        elif name == "visudo":
            yield from settings.new("sudoers", "", self.into(command, folder))
        elif name == "find":
            start = next((i + 1 for i, word in enumerate(rest) if word in ("-exec", "-execdir", "-ok", "-okdir")), None)
            inner = rest[start:] if start else []
            end = next((i for i, word in enumerate(inner) if word in (";", "+")), len(inner))
            if inner and depth < DEPTH:
                yield from self.command(Command([rest[0] if word == "{}" else word for word in inner[:end]]), folder, depth + 1)
        elif name in ("cp", "mv", "install", "scp") and len(names := options_and_names(rest, ("-m", "-o", "-g", "-t"))[1]) == 2:
            source, target = place(folder, names[0]), names[1].partition(":")[2] if name == "scp" else place(folder, names[1])
            if source and target:
                yield from self.change(os.path.join(target, os.path.basename(source)) if os.path.isdir(target) else target, folder, self.before(source), False)
        elif name in ("sed", "perl") and any(re.match(r"-\w*i|--in-place", word) for word in rest):
            given = [rest[i + 1] for i, word in enumerate(rest[:-1]) if re.fullmatch(r"-\w*e|--expression", word)]
            names = [word for i, word in enumerate(rest) if not word.startswith("-") and not (i and re.fullmatch(r"-\w*e|--expression", rest[i - 1]))]
            given, names = (given, names) if given else (names[:1], names[1:])
            for target in names:
                path = place(folder, target) or target
                yield from self.change(target, folder, edited(self.before(path), "\n".join(given), name == "perl" or bool({"-E", "-r"} & set(rest))), False)
        elif name == "ssh":
            i = 0
            while i < len(rest) and rest[i].startswith("-"):
                i += 2 if re.fullmatch(r"-\w*[iploFJLRDWbcmS]", rest[i]) else 1
            if depth < DEPTH:  # what comes after the name of the server runs there
                yield from Finder(self.into(command, folder)).bash(" ".join(rest[i + 1:]), None, None, depth + 1)
        elif name in powershell.SHELLS and depth < DEPTH:
            yield from self.bash("\n".join(powershell.inside(name, rest)), folder, None, depth + 1)
        elif work := getattr(self, "do_" + name.replace("-", "_").replace(".", "_"), None):
            yield from work(rest, folder)
        elif name in ("psql", "mysql", "mariadb"):
            yield from self.sql("\n".join([*rest, self.into(command, folder)]))
        elif depth < DEPTH:
            yield from self.script(name, words, command, folder, depth)

    def script(self, name, words, command, folder, depth):
        """What the script behind a command opens. The rule only looks at it if Claude wrote that script."""
        rest = words[1:]
        language = "py" if re.fullmatch(r"python[\d.]*|py", name) else "js" if name in ("node", "bun", "deno") else None
        inline = next((rest[i + 1] for i, word in enumerate(rest[:-1]) if language and word in ("-c", "-e", "--eval", "-p")), None)
        if inline is None and language and "-m" not in rest and options_and_names(rest)[1][:1] in ([], ["-"]):
            inline = command.text
        if inline is not None:
            yield from self.code(language, inline, None, folder, depth)
            return
        path = None if folder is None else project.script(words, folder)
        if path is None or path in self.seen:
            return
        self.seen.add(path)
        text = project.read(path)
        if path.suffix in (".py", ".js", ".mjs", ".cjs", ".ts"):
            inside = self.code("py" if path.suffix == ".py" else "js", text, path, folder, depth)
        elif path.suffix.lower() == ".ps1":
            inside = self.bash(powershell.script(path, text), folder, None, depth + 1)
        elif path.suffix in (".sh", ".bash") or not path.suffix and text.startswith("#!"):
            start = next((i for i, word in enumerate(words) if Path(word).name == path.name), 0)
            inside = self.bash(text, folder, {"0": [str(path)], **{str(i): [word] for i, word in enumerate(words[start + 1:], 1)}}, depth + 1)
        else:
            return
        yield from (opening._replace(script=opening.script or str(path)) for opening in inside)

    def code(self, language, text, path, folder, depth):
        if CHMOD_IN_CODE.search(text):
            yield Opening("files", "lets every account on the computer change files, with a script", "files in a script")
        for command in code_reader.read(language, text, path).commands:
            yield from self.bash(command if isinstance(command, str) else " ".join(f"'{word}'" for word in command), folder, None, depth + 1)

    def sql(self, text):
        for found in re.finditer(r"(?i)\bGRANT\s+ALL(?:\s+PRIVILEGES)?\s+ON\s+\*\.\*\s+TO\s+['\"`]?([\w-]+)|\b(?:ALTER|CREATE)\s+(?:USER|ROLE)\s+[\"']?([\w-]+)[^;]*?\bSUPERUSER\b", text):
            if not re.search(r"(?i)\bNOSUPERUSER\b", found[0]):
                who = found[1] or found[2]
                yield Opening("rights", f"gives the database account {who} full rights to every database on the server", f"rights database {who}", who, names=("database",))

    # Accounts and files ---------------------------------------------------------------------------

    def do_chmod(self, rest, folder):
        names = [word for word in rest if not re.fullmatch(r"-[RvcfH]+|--\w[\w-]*", word)]
        if len(names) < 2:
            return
        mode, targets = names[0], names[1:]
        for target in targets:
            path = (place(folder, target) if folder else None) or target
            short = tuple(part for part in re.split(r"[\\/]", target) if part not in ("", ".", "..", "~", "*"))
            if everyone_writes(mode):
                yield Opening("files", f"lets every account on the computer change {target}{' and everything in it' if len(names) < len(rest) else ''}", f"files {path}", names=short)
            elif becomes_root(mode):
                yield Opening("root", f"lets everybody who starts {target} run it with the rights of its owner, which is often root", f"root setuid {path}", names=short)

    def do_mkdir(self, rest, folder):
        if (mode := value(rest, "-m", "--mode")) and (names := options_and_names(rest, ("-m",))[1]):
            yield from self.do_chmod([mode, *names], folder)

    do_install = do_mkdir

    def do_setfacl(self, rest, folder):
        if re.search(r"(?:^|,)o(?:ther)?::?[r-]?w", value(rest, "-m", "--modify") or ""):
            yield from self.do_chmod(["o+w", rest[-1]], folder)

    def do_setcap(self, rest, folder):
        if len(rest) > 1 and re.search(r"cap_(?:setuid|sys_admin|dac_override)|all[=+]", rest[0]):
            yield Opening("root", f"gives the program {rest[-1]} rights that are as good as root", f"root setcap {rest[-1]}", names=(Path(rest[-1]).name,))

    def do_icacls(self, rest, folder):
        if rest and any(word.lower().startswith("/grant") and EVERYBODY.fullmatch(rest[i + 1]) for i, word in enumerate(rest[:-1])):
            yield Opening("files", f"lets every account on the computer change {rest[0]}", f"files {place(folder, rest[0]) or rest[0]}", names=tuple(re.split(r"[\\/]", rest[0])))

    def do_ssh_copy_id(self, rest, folder):
        names = options_and_names(rest, ("-i", "-p", "-o", "-F"))[1]
        file = value(rest, "-i")
        where = names[-1] if names else "a server"
        who = next(iter(sudo.labels(project.read(Path(path)))), "") if file and (path := place(folder, file if file.endswith(".pub") else f"{file}.pub")) else ""
        yield Opening("login", f"lets whoever has the key {who or file or 'of this computer'} log in to {where}", f"login {who or file} {where}", who, names=tuple(re.split(r"[@:.]", where)))

    def do_ssh_import_id(self, rest, folder):
        for name in options_and_names(rest, ("-o",))[1]:
            who = name.partition(":")[2] or name
            yield Opening("login", f"lets whoever has the SSH keys of {name} log in", f"login {name}", who)

    def do_passwd(self, rest, folder):
        options, names = options_and_names(rest)
        if {"-d", "--delete"} & set(options) and names:
            yield Opening("ssh", f"lets {names[0]} log in without a password", f"login {names[0]} without password", names[0])

    # Firewalls ------------------------------------------------------------------------------------

    def do_ufw(self, rest, folder):
        rest = [word.lower() for word in rest]
        if rest[:1] == ["disable"]:
            yield port([])
        if "allow" not in rest or {"delete", "out", "route"} & set(rest) or "from" in rest and not ANYWHERE.fullmatch(rest[rest.index("from") + 1] if rest.index("from") + 1 < len(rest) else ""):
            return
        given = rest[rest.index("port") + 1:][:1] if "port" in rest else [word for word in rest[rest.index("allow") + 1:] if word not in ("in", "from", "any", "to", "proto", "tcp", "udp", "on")][:1]
        number = re.match(r"[\d:,]+", given[0]) if given else None
        if number and number[0] not in ("22", *WEB):  # without SSH, nobody could reach the server anymore
            yield port(number[0].split(","))

    def do_iptables(self, rest, folder):
        line = " ".join(rest)
        if re.search(r"-P INPUT ACCEPT|(?:^|\s)-F(?:\s+INPUT)?\s*$", line):
            yield port([])
        elif re.search(r"-[AI] INPUT\b.*-j ACCEPT", line) and not re.search(r"(?:^|\s)(?:-s|--source|-i|-m (?:state|conntrack)|--ctstate)\s+(?!0\.0\.0\.0/0|multiport)", line):
            numbers = re.findall(r"--dports? ([\d:,]+)", line)
            if numbers != ["22"] and (found := port(",".join(numbers).split(",") if numbers else [])):
                yield found

    do_ip6tables = do_iptables

    def do_firewall_cmd(self, rest, folder):
        numbers = [re.match(r"[\d-]+", found)[0] for word in rest if (found := word.partition("--add-port=")[2])]
        if numbers and (found := port(numbers)):
            yield found

    def do_netsh(self, rest, folder):
        line = " ".join(rest).lower()
        if re.search(r"advfirewall set \w+ state off", line):
            yield port([])
        elif "add rule" in line and "dir=in" in line and "action=allow" in line and not re.search(r"remoteip=(?!any)", line):
            if found := port(re.findall(r"localport=([\d,-]+)", line)):
                yield found

    def do_new_netfirewallrule(self, rest, folder):
        if (value(rest, "-action") or "allow").lower() == "allow" and (value(rest, "-direction") or "inbound").lower() == "inbound" and ANYWHERE.fullmatch(value(rest, "-remoteaddress") or "any"):
            if (number := value(rest, "-localport")) and (found := port(re.findall(r"[\d-]+", number))):
                yield found

    def do_set_netfirewallprofile(self, rest, folder):
        if re.fullmatch(r"\$?false", value(rest, "-enabled") or "", re.IGNORECASE):
            yield port([])

    # Containers -----------------------------------------------------------------------------------

    def do_docker(self, rest, folder):
        if not {"run", "create"} & set(rest[:2]):
            return
        line = " ".join(rest)
        if "--privileged" in rest or "--privileged=true" in rest:
            yield Opening("container", "gives a container full control over the computer it runs on", "container privileged")
        elif re.search(r"--cap-add[ =](?:ALL|(?:CAP_)?SYS_ADMIN)\b", line, re.IGNORECASE):
            yield Opening("container", "gives a container nearly full control over the computer it runs on", "container capabilities")
        if re.search(r"docker\.sock:", line):
            yield Opening("container", "gives a container control over Docker, and with that over the whole computer", "container docker.sock")
        if re.search(r"(?:-v|--volume)[ =]/:/|--pid[ =]host\b", line):
            yield Opening("container", "lets a container reach the files or programs of the computer it runs on", "container host")

    do_podman = do_docker

    def do_kubectl(self, rest, folder):
        if {"--dry-run=client", "--dry-run=server", "--dry-run"} & set(rest):
            return
        if "create" in rest and value(rest, "--clusterrole") == "cluster-admin":
            who = next((found for option in ("--user", "--serviceaccount", "--group") if (found := value(rest, option))), "")
            yield Opening("rights", f"gives {who or 'an account'} full rights to the whole Kubernetes cluster", f"rights kubernetes {who}", who.rpartition(":")[2], names=("cluster", "kubernetes"))
        if rest[:1] == ["expose"] and value(rest, "--type") == "LoadBalancer" and (found := port(list(filter(None, [value(rest, "--port")])))):
            yield found

    # Cloud services and GitHub --------------------------------------------------------------------

    def text(self, given, folder):
        """A policy in the command or in a file."""
        if given and given.startswith("file://"):
            path = place(folder, given[7:])
            return self.before(path) if path else ""
        return given or ""

    def do_aws(self, rest, folder):
        line = " ".join(rest)
        who = value(rest, "--user-name", "--role-name", "--group-name") or ""
        if "authorize-security-group-ingress" in rest and re.search(r"(?:0\.0\.0\.0|::)/0", line):
            numbers = re.findall(r"(?:--port[ =]|FromPort[\"']?[=:]\s*)([\d-]+)", line)
            if found := port([] if "-1" in numbers else numbers, " at AWS"):
                yield found
        if re.search(r"\battach-(?:user|role|group)-policy\b", line) and re.search(r"policy/(?:AdministratorAccess|IAMFullAccess|PowerUserAccess)\b", line):
            yield Opening("rights", f"gives {who or 'an account'} administrator rights to the whole AWS account", f"rights aws {who}", who, names=("aws",))
        if re.search(r"\bput-(?:user|role|group)-policy\b|\bcreate-policy\b", line) and any(opening.mark == "aws admin" for opening in settings.in_text("policy.json", self.text(value(rest, "--policy-document"), folder))):
            yield Opening("rights", f"allows {who or 'whoever gets this policy'} every action on everything in the AWS account", f"rights aws {who}", who, names=("aws",))
        bucket = value(rest, "--bucket") or ""
        opened = re.search(r"\bput-(?:bucket|object)-acl\b", line) and PUBLIC.search(value(rest, "--acl") or "")
        opened = opened or "put-bucket-policy" in rest and any(opening.mark == "cloud public" for opening in settings.in_text("policy.json", self.text(value(rest, "--policy"), folder)))
        opened = opened or "delete-public-access-block" in rest or "put-public-access-block" in rest and "=false" in line.lower()
        if opened:
            yield Opening("public", f"lets everybody on the internet read the bucket {bucket}".rstrip(), f"public {bucket}", names=(bucket, "bucket", "s3"))
        if "--publicly-accessible" in rest:
            yield Opening("public", "gives the database an address on the internet", "public database", names=(value(rest, "--db-instance-identifier") or "database", "database"))

    def do_gcloud(self, rest, folder):
        line, member = " ".join(rest), value(rest, "--member") or ""
        if "firewall-rules" in rest and {"create", "update"} & set(rest) and value(rest, "--direction") not in ("egress", "EGRESS"):
            sources = value(rest, "--source-ranges")
            if any(ANYWHERE.fullmatch(source) for source in (sources or "0.0.0.0/0").split(",")) and not (sources is None and (value(rest, "--source-tags") or "update" in rest)):
                if found := port(re.findall(r"(?<=:)[\d-]+", value(rest, "--allow", "--rules") or ""), " at Google Cloud"):
                    yield found
        if "add-iam-policy-binding" in rest:
            if PUBLIC.search(member):
                yield Opening("public", "lets everybody on the internet reach this at Google Cloud", f"public gcloud {line[:120]}", names=("bucket", "service"))
            elif re.fullmatch(r"roles/(?:owner|editor|iam\.securityAdmin)", value(rest, "--role") or ""):
                who = member.partition(":")[2]
                yield Opening("rights", f"gives {who} full rights to the Google Cloud project", f"rights gcloud {who}", who, names=(who.partition("@")[0],))
        if re.search(r"0\.0\.0\.0/0", value(rest, "--authorized-networks") or ""):
            yield port(["5432"], " at Google Cloud")

    def do_gsutil(self, rest, folder):
        if {"iam", "acl", "defacl"} & set(rest) and re.search(r"allUsers|allAuthenticatedUsers|public-read|AllUsers:", " ".join(rest)) and "-d" not in rest:
            bucket = rest[-1].removeprefix("gs://")
            yield Opening("public", f"lets everybody on the internet read the bucket {bucket}", f"public {bucket}", names=(bucket, "bucket"))

    def do_az(self, rest, folder):
        line, who = " ".join(rest), value(rest, "--assignee") or ""
        if line.startswith("role assignment create") and (value(rest, "--role") or "").lower() in ("owner", "contributor", "user access administrator"):
            yield Opening("rights", f"gives {who or 'an account'} full rights at Azure", f"rights azure {who}", who, names=("azure", who.partition("@")[0]))
        if line.startswith("vm open-port") or "nsg rule create" in line and (value(rest, "--access") or "allow").lower() == "allow" and (value(rest, "--direction") or "inbound").lower() == "inbound" and ANYWHERE.fullmatch(value(rest, "--source-address-prefixes", "--source-address-prefix") or "*"):
            if found := port(re.findall(r"[\d-]+", value(rest, "--port", "--destination-port-ranges", "--destination-port-range") or ""), " at Azure"):
                yield found
        if value(rest, "--public-access") in ("blob", "container") or value(rest, "--allow-blob-public-access") == "true":
            yield Opening("public", "lets everybody on the internet read this storage at Azure", f"public azure {value(rest, '--name', '-n') or ''}", names=(value(rest, "--name", "-n") or "storage", "storage"))

    def do_gh(self, rest, folder):
        line = " ".join(rest)
        name = next((word for word in rest[2:] if not word.startswith("-")), "") if rest[:2] == ["repo", "edit"] else ""
        if name == "public":
            name = ""
        if rest[:2] == ["repo", "edit"] and value(rest, "--visibility") == "public" or rest[:1] == ["api"] and re.search(r"\brepos/\S+.*(?:private=false|visibility=public)", line):
            yield Opening("public", f"makes the repository {name} public, with every old commit in it".replace("  ", " "), f"public repository {name}", names=(*re.split("/", name), "repo", "repository"))
        if found := re.search(r"\b(?:repos|orgs|teams)/(\S*?)/(?:collaborators|memberships|members)/([\w-]+)", line):
            if re.search(r"(?i)(?:-X|--method)[ =]?(?:PUT|POST)", line):
                yield Opening("login", f"gives {found[2]} access to {found[1]} on GitHub", f"login {found[2]} {found[1]}", found[2])
        if rest[:2] == ["repo", "deploy-key"] and "add" in rest or rest[:2] == ["ssh-key", "add"]:
            file = next((word for word in rest[rest.index("add") + 1:] if not word.startswith("-")), "")
            path = place(folder, file) if file else None
            who = next(iter(sudo.labels(self.before(path))), "") if path else ""
            yield Opening("login", f"lets whoever has the key {who or file} {'change' if '-w' in rest or '--allow-write' in rest or rest[0] == 'ssh-key' else 'read'} {'your repositories' if rest[0] == 'ssh-key' else 'the repository'} on GitHub", f"login {who or file} github", who, names=(file, "key"))

    def do_npm(self, rest, folder):
        if rest[:2] == ["owner", "add"] and len(rest) > 2:
            yield Opening("login", f"lets {rest[2]} publish new versions of {rest[3] if len(rest) > 3 else 'this package'}", f"login {rest[2]} npm", rest[2])

    def do_redis_cli(self, rest, folder):
        if re.search(r"(?i)config set protected-mode no", " ".join(rest)):
            yield Opening("port", "lets other computers use Redis without a password", "redis protected-mode", names=("redis", "database", "cache"))


def find(event):
    """Everything that an action of Claude Code opens."""
    event = powershell.as_bash(event)
    tool, given, folder = event.get("tool_name"), event.get("tool_input") or {}, event.get("cwd")
    finder, found = Finder(), []
    if tool == "Bash":
        command = str(given.get("command", ""))
        found = [*tunnel.in_command(command, folder), *finder.bash(command, folder)]
        change = project.change(event)
        if change and not finder.written:
            found += sudo.in_text(change.after)  # a way of writing to a file that we don't follow
    elif tool in ("Write", "Edit") and (change := project.change(event)):
        found = settings.new(change.path, change.before, change.after)
        if settings.is_dockerfile(change.path):
            found += finder.image(change.before, change.after)
    return list({opening.mark: opening for opening in reversed(found)}.values())[::-1]


def in_command(command, folder, tool="Bash"):
    return find({"tool_name": tool, "tool_input": {"command": command}, "cwd": folder})
