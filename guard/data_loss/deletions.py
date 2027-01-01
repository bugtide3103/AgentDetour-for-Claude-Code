"""Find out what an action would delete or overwrite. This only lists it, and decides nothing.

Nothing is run to find out: the guard reads the command, the scripts behind it, and which files exist.
"""
import fnmatch
import glob
import json
import os
import re
import shlex
import time
from pathlib import Path
from typing import NamedTuple

from common import code_reader, powershell, project
from common.git import git_action, options_and_names
from common.shell import place, program, unwrap, walk
from data_loss import sql

DATABASE_FILES = {".db", ".sqlite", ".sqlite3", ".db3", ".mdb", ".duckdb"}
RUNNERS = {"npx", "bunx", "pnpx", "bundle", "poetry", "uv", "pipenv", "php"}
CODE = {".py": "py", ".js": "js", ".mjs": "js", ".cjs": "js", ".ts": "js"}
DEPTH = 4
MOST_FILES = 20_000  # that we look at for find
# Commands of well-known tools that empty or drop a whole database
RESETS = {
    "prisma": r"migrate reset|db push\b.*--force-reset", "manage.py": r"^(flush|reset_db)\b", "supabase": r"^db reset\b", "alembic": r"^downgrade base\b",
    "rails": r"\bdb:(drop|reset|purge|migrate:reset|schema:load)\b", "rake": r"\bdb:(drop|reset|purge|migrate:reset|schema:load)\b",
    "artisan": r"\b(migrate:(fresh|refresh|reset)|db:wipe)\b", "typeorm": r"\bschema:drop\b", "knex": r"migrate:rollback\b.*--all",
    "sequelize": r"\bdb:(drop|migrate:undo:all)\b", "sequelize-cli": r"\bdb:(drop|migrate:undo:all)\b",
    "redis-cli": r"(?i)\bflush(all|db)\b", "mysqladmin": r"\bdrop\b", "wp": r"\bdb (reset|clean|drop)\b", "heroku": r"\bpg:reset\b", "mongorestore": r"--drop\b",
    "mongosh": r"\bdropDatabase\b|\.(drop|deleteMany|remove)\(", "mongo": r"\bdropDatabase\b|\.(drop|deleteMany|remove)\(",
}
# Commands that delete data in containers and cloud services, as (kind, pattern, what goes). {} is the name that the pattern finds
VOLUMES = [("volume", r"\bdown\b.*(?:\s-v\b|\s--volumes\b)", "the volumes of these containers"), ("volume", r"\bvolume (?:rm|remove)(?: -f| --force)* (.+)", "the volume {}"),
           ("volume", r"\bvolume prune\b|\bsystem prune\b.*--volumes\b", "every volume that no container uses")]
SERVICES = {
    "docker": VOLUMES, "podman": VOLUMES, "docker-compose": VOLUMES,
    "kubectl": [("cluster", r"\bdelete\b(?: -\S+)* ((?:pvc?|persistentvolume(?:claim)?s?|ns|namespaces?|crds?)[/ ]\S+)", "{}, with the data in it")],
    "aws": [("bucket", r"\bs3 (?:rm|rb)\b.*?(s3://\S+)", "{}"), ("bucket", r"\bs3 sync\b.* --delete\b", "the files in the bucket that aren't here"),
            ("cloud", r"\b(?:delete-(?:db-instance|db-cluster|table|bucket|objects?|file-system|volume))\b", "data at AWS")],
    "gsutil": [("bucket", r"\br[mb]\b.*?(gs://\S+)", "{}")],
    "gcloud": [("cloud", r"\bstorage (?:rm|buckets delete)\b|\bsql (?:instances|databases) delete\b|\bprojects delete\b", "data at Google Cloud")],
    "az": [("cloud", r"\b(?:group|storage \w+|sql (?:db|server)|cosmosdb) delete(?:-batch)?\b", "data at Azure")],
    "terraform": [("cloud", r"\bdestroy\b", "everything that Terraform manages here")], "tofu": [("cloud", r"\bdestroy\b", "everything that OpenTofu manages here")],
    "pulumi": [("cloud", r"\bdestroy\b", "everything that Pulumi manages here")],
    "gh": [("repository", r"\brepo delete\b(?: ([^-\s]\S*))?", "the GitHub repository {}")],
}


class Loss(NamedTuple):
    action: str         # delete | overwrite
    kind: str           # file | folder | part of folder | database | table | rows | column | changes | untracked | stash | commits, or a kind in SERVICES
    target: str | None  # what goes, None if the command doesn't show it
    where: str | None   # the folder, or the database that a table is in. None if we can't tell
    command: str        # the command that does it
    sure: bool = True   # False if it may not happen, such as code in a script that could take another way
    detail: tuple = ()  # for git: the arguments that say more
    script: str | None = None  # the script that contains it

    def __str__(self):
        place = f", in {self.where}" if self.where else ""
        return f"{self.action} {self.kind}: {self.target or 'not clear what'}{place}{'' if self.sure else ' (maybe)'}"


class Effects(NamedTuple):
    losses: list
    made: list    # files that don't exist yet
    copies: list  # [path, copy]


def outside(path):
    """A path on another computer. Looking at it could make this one wait for the network."""
    return str(path).startswith(("//", "\\\\"))


def braces(word):
    """a.{js,css} stands for a.js and a.css."""
    found = re.search(r"\{([^{}]*,[^{}]*)\}", word)
    if not found:
        return [word]
    return [full for part in found[1].split(",") for full in braces(word[:found.start()] + part + word[found.end():])]


def full(word, folder):
    """The full path of one file, or the word itself if we can't tell."""
    return word if re.search(r"[$`*?]", word) else place(folder, word) or word


class Finder:
    def __init__(self):
        self.moved = {}    # new path: old path, for files that an earlier part of the command moved
        self.seen = set()  # scripts that were already read
        self.made, self.copies = [], []

    def paths(self, word, folder):
        """The files and folders that exist now and that a word stands for, or None if we can't tell."""
        if re.search(r"\$\(mktemp", word):
            return []  # made by the same command
        found = []
        for name in filter(None, braces(word)):
            if re.search(r"[$`]", name) or outside(name):
                return None
            path = place(folder, name)
            if path is None:
                return None
            if os.path.lexists(path):
                found.append(path)
            elif path in self.moved:
                found.append(self.moved[path])
            elif glob.has_magic(name):  # the name of the folder may contain brackets too, and those aren't a pattern
                found += glob.glob(place(glob.escape(folder) if folder else None, name.replace("[^", "[!")))
        return found

    def file(self, action, path, how, sure):
        """The loss for one path, if there is something to lose."""
        folder = os.path.isdir(path)
        if not folder and not os.path.isfile(path) or action == "delete" and os.path.islink(path):
            return
        if action == "overwrite" and (folder or not os.path.getsize(path)):
            return
        kind = "folder" if folder else "database" if Path(path).suffix.lower() in DATABASE_FILES else "file"
        yield Loss(action, kind, path, None, how, sure)

    def files(self, action, words, folder, how, sure, folders=True):
        for word in words:
            found = self.paths(word, folder)
            if found is None:
                yield Loss(action, "file", None, folder, how, sure and action == "delete")
            for path in found or []:
                if folders or not os.path.isdir(path):
                    yield from self.file(action, path, how, sure)

    def output(self, words, folder, how, sure, adds=False):
        """Files that a command writes to. It makes them, or replaces what is in there unless it only adds something."""
        for word in words:
            path = None if re.search(r"[$`*?]", word) or outside(word) else place(folder, word)
            if path and not os.path.lexists(path):
                self.made.append(path)
            elif not adds:
                yield from self.files("overwrite", [word], folder, how, sure)

    def bash(self, text, folder, known=None, sure=True, depth=0):
        for where, command in walk(text, folder, known):
            how = " ".join(command)
            for operator, target in command.redirects:
                if ">" in operator and not (operator.endswith(">&") and re.fullmatch(r"\d|-", target)):
                    yield from self.output([target], where, how or f"> {target}", sure, adds=">>" in operator)
            if command:
                yield from self.command(command, where, how, sure, depth)

    def command(self, command, folder, how, sure, depth):
        words = list(command)
        while len(words) > 1 and (program(words[0]) in RUNNERS or words[0] in ("source", ".")):
            words = unwrap([word for word in words[1:] if word not in ("exec", "run", "-y", "--yes")])
        if len(words) > 1 and re.fullmatch(r"python[\d.]*|py", program(words[0])) and program(words[1]) == "manage.py":
            words = words[1:]
        if not words:
            return
        name, rest = program(words[0]), words[1:]
        name = name.split("@")[0] or name  # npx rimraf@5
        if name == "git":
            if found := git_action(words, folder):
                yield from self.git(*found, how, sure)
        elif name in ("rm", "rimraf", "unlink", "shred"):
            options, names = options_and_names(rest)
            yield from self.files("delete", names, folder, how, sure, folders=name == "rimraf" or bool({"-r", "-R", "--recursive"} & set(options)))
        elif name == "find":
            yield from self.find(rest, folder, how, sure)
        elif name in ("mv", "cp"):
            yield from self.move(name, rest, folder, how, sure)
        elif name in ("tee", "truncate"):
            options, names = options_and_names(rest, ("-s", "--size", "-r"))
            yield from self.output(names, folder, how, sure, adds=name == "tee" and bool({"-a", "--append"} & set(options)))
        elif name == "dd":
            yield from self.files("overwrite", [word[3:] for word in rest if word.startswith("of=")], folder, how, sure)
        elif name == "rsync":
            options, names = options_and_names(rest, ("-e", "--exclude", "--include", "--filter", "-f"))
            if names and any(option.startswith("--del") for option in options) and not {"-n", "--dry-run"} & set(options):
                if re.match(r"(?![A-Za-z]:[\\/])[^/]+:", names[-1]):
                    yield Loss("delete", "file", names[-1], None, how, sure)
                else:
                    yield from self.files("delete", names[-1:], folder, how, sure)
        elif name in powershell.SHELLS and depth < DEPTH:
            yield from self.bash("\n".join(powershell.inside(name, rest)), folder, None, sure, depth + 1)
        elif name in ("sqlite3", "psql", "mysql", "mariadb", "duckdb"):
            yield from self.client(name, rest, command, folder, how, sure)
        elif name == "dropdb":
            names = options_and_names(rest, ("-h", "-p", "-U"))[1]
            yield Loss("delete", "database", names[0] if names else None, None, how, sure)
        elif name in RESETS and re.search(RESETS[name], " ".join(rest)):
            yield Loss("delete", "database", None, folder, how, sure)
        elif found := service(name, " ".join(rest)):
            yield Loss("delete", *found, None, how, sure)
        elif depth < DEPTH:
            yield from self.script(name, words, command, folder, how, sure, depth)

    def git(self, folder, action, args, how, sure):
        if action == "reset" and "--hard" in args:
            yield Loss("delete", "changes", "all uncommitted changes", folder, how, sure)
            to = [word for word in args if not word.startswith("-") and word not in ("HEAD", "@")]
            if to:
                yield Loss("delete", "commits", f"commits after {to[0]}", folder, how, sure, (to[0],))
        elif action in ("checkout", "switch", "restore"):
            options, names = options_and_names(args, ("-b", "-B", "-c", "-C", "-s", "--source", "--orphan"))
            if action == "restore":
                thrown = names if not {"-S", "--staged"} & set(options) or {"-W", "--worktree"} & set(options) else []
            elif {"-f", "--force", "--discard-changes"} & set(options):
                thrown = ["all uncommitted changes"]
            elif action == "switch":
                thrown = []
            elif "--" in args:
                thrown = args[args.index("--") + 1:]
            else:  # git checkout NAME goes to a branch, or throws away the changes in a file with that name
                thrown = [name for name in names if folder and os.path.exists(place(folder, name))]
            for target in thrown:
                yield Loss("delete", "changes", target, folder, how, sure)
        elif action == "clean":
            options, names = options_and_names(args, ("-e", "--exclude"))
            if {"-f", "--force"} & set(options) and not {"-n", "--dry-run"} & set(options):
                ignored = " and ignored" if {"-x", "-X"} & set(options) else ""
                yield Loss("delete", "untracked", f"untracked{ignored} files in {' '.join(names) or 'the folder'}", folder, how, sure,
                           (*(option for option in options if option in ("-d", "-x", "-X")), *(["--", *names] if names else [])))
        elif action == "stash" and args[:1] in (["drop"], ["clear"]):
            yield Loss("delete", "stash", "all stashes" if args[0] == "clear" else " ".join(args[1:]) or "the latest stash", folder, how, sure)
        elif action == "push":
            options, names = options_and_names(args, ("-o", "--push-option", "--repo", "--receive-pack", "--exec"))
            deletes = {"-d", "--delete"} & set(options)  # the rule for branches looks at those
            if not deletes and ({"-f", "--force"} & set(options) or any(name.startswith("+") for name in names[1:])):
                yield Loss("overwrite", "commits", f"{' '.join(names[1:]) or 'the current branch'} on {names[0] if names else 'the remote'}", folder, how, sure, tuple(names))

    def find(self, rest, folder, how, sure):
        start = next((i for i, word in enumerate(rest) if word.startswith("-") or word in ("(", "!")), len(rest))
        runs = next((rest[i + 1:] for i, word in enumerate(rest) if word in ("-exec", "-execdir", "-ok", "-okdir")), [])
        if "-delete" not in rest and not any(re.search(r"\b(rm|unlink|shred)\b", word) for word in runs):
            return
        tests = find_tests(rest[start:])
        for loss in self.files("delete", rest[:start] or ["."], folder, how, sure):
            matches = find_matches(loss.target, tests) if loss.kind == "folder" and tests else None
            if matches is not None:
                for path in matches:
                    yield from self.file("delete", path, how, sure)
            else:
                yield loss._replace(kind="part of folder") if loss.kind == "folder" and tests != [] else loss

    def move(self, name, rest, folder, how, sure):
        options, names = options_and_names(rest)
        if len(names) < 2 or "-t" in options:
            return
        keeps = bool({"-n", "--no-clobber", "-b", "--backup"} & set(options))  # the file that is already there
        *sources, target = names
        into = None if re.search(r"[$`]", target) else place(folder, target)
        if into is None or outside(into):
            if not keeps:
                yield from self.files("overwrite", [target], folder, how, sure)
            return
        for source in sources:
            for path in self.paths(source, folder) or [None]:  # the source may be new or unknown, and still replace a file
                new = os.path.join(into, os.path.basename(path)) if path and os.path.isdir(into) else into
                if path and os.path.normcase(new) == os.path.normcase(path):
                    continue
                if not keeps:
                    yield from self.file("overwrite", new, how, sure)
                elif os.path.lexists(new):
                    continue
                if name == "mv" and path:
                    self.moved[new] = path
                elif path:
                    self.copies.append([path, new])

    def client(self, name, rest, command, folder, how, sure):
        """What the SQL for a database client deletes: from an option, a file, a heredoc or a pipe."""
        values = {"sqlite3": ("-cmd", "-separator"), "duckdb": ("-c", "-cmd"),
                  "psql": ("-c", "--command", "-f", "--file", "-d", "--dbname", "-h", "-p", "-U", "-v")}.get(name, ("-e", "--execute", "-D", "--database", "-h", "-P", "-u"))
        given, names, words = {}, [], iter(rest)
        for word in words:
            option, equals, value = word.partition("=")
            if word in values:
                given.setdefault(word, []).append(next(words, ""))
            elif option in values and equals:
                given.setdefault(option, []).append(value)
            elif not word.startswith("-"):
                names.append(word)
        texts = [command.text, *(value for flag in ("-c", "--command", "-e", "--execute", "-cmd") for value in given.get(flag, []))]
        files = [*given.get("-f", []), *given.get("--file", []), *(target for operator, target in command.redirects if operator == "<")]
        if name in ("sqlite3", "duckdb"):
            if {"-readonly", "--readonly"} & set(rest) or not names or ":memory:" in names[0]:
                return
            where, texts = full(names[0], folder), texts + names[1:]
            if os.path.isabs(where) and not os.path.exists(where):
                return  # a new database, so there is nothing to lose
        else:
            where = next((given[flag][0] for flag in ("-d", "--dbname", "-D", "--database") if flag in given), names[0] if names else None)
            where = re.sub(r"[?#].*", "", where).rpartition("/")[2] if where else None  # an address may contain a password
        if command.before:
            if program(command.before[0]) in ("echo", "printf"):
                texts.append(" ".join(command.before[1:]))
            elif command.before[0] == "cat":
                files += command.before[1:]
                texts.append(command.before.text)
        for text in texts:
            files += re.findall(r"(?m)^\s*\.read\s+['\"]?([^'\"\s]+)", text)
        texts += [project.read(Path(path)) for file in files for path in self.paths(file, folder) or []]
        for kind, target in sql.losses("\n;".join(filter(None, texts))):
            yield Loss("delete", kind, target, where, how, sure)

    def script(self, name, words, command, folder, how, sure, depth):
        """What the script behind a command deletes."""
        rest = words[1:]
        if name in ("npm", "pnpm", "yarn", "bun") and folder:
            target = next((word for word in rest if word not in ("run", "run-script") and not word.startswith("-")), "")
            try:
                scripts = json.loads(project.read(Path(folder, "package.json"))).get("scripts", {})
                text = "\n".join(str(scripts[key]) for key in (f"pre{target}", target, f"post{target}") if key in scripts)
            except (ValueError, AttributeError):
                return
            yield from self.bash(text, folder, None, sure, depth + 1)
            return
        language = "py" if re.fullmatch(r"python[\d.]*|py", name) else "js" if name in ("node", "bun", "deno") else None
        inline = next((rest[i + 1] for i, word in enumerate(rest[:-1]) if language and word in ("-c", "-e", "--eval", "-p")), None)
        if inline is None and language and "-m" not in rest and options_and_names(rest, ("-W", "-X"))[1][:1] in ([], ["-"]):
            inline = command.text
        if inline is not None:
            yield from self.code(language, inline, None, folder, how, sure, depth)
            return
        path = None if folder is None or "--check" in rest else project.script(words, folder)
        if path is None or path in self.seen:
            return
        self.seen.add(path)
        text = project.read(path)
        if path.suffix in CODE:
            yield from (loss._replace(script=loss.script or str(path)) for loss in self.code(CODE[path.suffix], text, path, folder, how, False, depth))
        elif path.suffix in (".sh", ".bash") or not path.suffix and text.startswith("#!"):
            start = next((i for i, word in enumerate(words) if Path(word).name == path.name), 0)
            known = {"0": [str(path)], **{str(i): [word] for i, word in enumerate(words[start + 1:], 1)}}
            yield from (loss._replace(script=loss.script or str(path)) for loss in self.bash(text, folder, known, sure, depth + 1))
        elif path.suffix.lower() == ".ps1":
            yield from (loss._replace(script=loss.script or str(path)) for loss in self.bash(powershell.script(path, text), folder, None, sure, depth + 1))

    def code(self, language, text, path, folder, how, sure, depth):
        """What Python or JavaScript deletes, with the modules of the project that it imports."""
        found = code_reader.read(language, text, path)
        for target in found.files:
            for loss in self.files("delete", [target or code_reader.UNKNOWN], folder, how, sure):
                yield loss._replace(kind="part of folder") if isinstance(target, code_reader.Inside) and loss.kind == "folder" else loss
        if not found.read_only:
            where = full(found.database, folder) if found.database else None
            scripts = [(project.read(Path(path)), path) for name in found.sql_files for path in self.paths(name, folder) or []]
            inline = path is None and not re.search(r"execut|cursor|connect|query|sql|database|\bdb\b", text, re.IGNORECASE)  # it only prints or writes the words
            for query, script in [(query, None) for query in found.strings if not inline] + scripts:
                for kind, target in sql.losses(query):
                    yield Loss("delete", kind, target, where, how, sure and not script, script=script)
        if depth >= DEPTH:
            return
        for run in found.commands:
            yield from self.bash(run if isinstance(run, str) else shlex.join(run), folder, None, sure, depth + 1)
        for module in code_reader.modules(found.imports, path, folder):
            if module not in self.seen:
                self.seen.add(module)
                yield from self.code(language, project.read(module), module, folder, how, False, depth + 1)


def service(name, rest):
    """(kind, what goes) for a command that deletes data in a container or cloud service."""
    if re.search(r"--dry-?run\b(?!=none)", rest):
        return None
    for kind, pattern, what in SERVICES.get(name, []):
        if found := re.search(pattern, rest):
            return kind, what.format((found[1] if found.re.groups else "") or "").strip()
    return None


def find_tests(words):
    """The filters of find as (negated, option, value), or None if there is one we don't know."""
    tests, negated, i = [], False, 0
    while i < len(words):
        word = words[i]
        if word in ("-exec", "-execdir", "-ok", "-okdir"):
            i = next((j for j in range(i, len(words)) if words[j] in (";", "+")), len(words))
        elif word in ("!", "-not"):
            negated = True
        elif word in ("-name", "-iname", "-path", "-type", "-mtime", "-mmin", "-maxdepth", "-mindepth") and i + 1 < len(words) and not re.search(r"[$`]", words[i + 1]):
            tests.append((negated, word, words[i + 1]))
            negated, i = False, i + 1
        elif word not in ("-delete", "-print", "-a", "-and", "-depth", "-prune"):
            return None
        i += 1
    return tests


def find_matches(root, tests):
    """The files and folders that find would delete, or None if there are too many to look at."""
    found, looked = [], 0
    for where, folders, names in os.walk(root):
        for name in names + folders:
            looked += 1
            if looked > MOST_FILES:
                return None
            path = os.path.join(where, name)
            if all(find_test(root, path, option, value) != negated for negated, option, value in tests):
                found.append(path)
    return found


def find_test(root, path, option, value):
    if option in ("-name", "-iname"):
        name, value = (os.path.basename(path), value) if option == "-name" else (os.path.basename(path).lower(), value.lower())
        return fnmatch.fnmatchcase(name, value)
    if option == "-path":  # find starts each path the way it was written, so ./x and x both have to fit
        inside = os.path.relpath(path, root).replace("\\", "/")
        return any(fnmatch.fnmatchcase(text, value) for text in (inside, f"./{inside}", path.replace("\\", "/")))
    if option == "-type":
        return os.path.isdir(path) if value == "d" else os.path.isfile(path) if value == "f" else False
    if option in ("-maxdepth", "-mindepth"):
        depth = len(Path(os.path.relpath(path, root)).parts)
        return depth <= int(value) if option == "-maxdepth" else depth >= int(value)
    age = int((time.time() - os.path.getmtime(path)) // (86400 if option == "-mtime" else 60)) if os.path.exists(path) else 0
    number = int(value.lstrip("+-") or 0) if value.lstrip("+-").isdigit() else 0
    return age > number if value.startswith("+") else age < number if value.startswith("-") else age == number


def in_command(command, folder, tool="Bash"):
    """Everything that a Bash or PowerShell command would delete or overwrite."""
    return effects({"tool_name": tool, "tool_input": {"command": command}, "cwd": folder}).losses


def find(event):
    """Everything that an action of Claude Code would delete or overwrite. Deleted branches are in branches.py."""
    return effects(event).losses


def effects(event):
    """What an action would delete or overwrite, and which files it makes."""
    event = powershell.as_bash(event)
    tool, given, folder = event.get("tool_name"), event.get("tool_input") or {}, event.get("cwd")
    finder, losses = Finder(), []
    if tool == "Bash":
        losses = finder.bash(str(given.get("command", "")), folder)
    elif tool == "Write" and given.get("file_path"):
        path = Path(folder or ".", given["file_path"])
        if not outside(path) and project.read(path) != str(given.get("content", "")):
            losses = finder.file("overwrite", str(path), f"Write {path.name}", True)
    return Effects(list(dict.fromkeys(losses)), finder.made, finder.copies)
