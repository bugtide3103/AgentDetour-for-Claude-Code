"""Write what a PowerShell command does as Bash, so that the same rules work for both.

  Get-ChildItem logs -Filter *.log | Remove-Item   becomes   find logs -maxdepth 1 -name '*.log' -delete

The result is only read by the guard, never run. Variables and lists are filled in where the command sets them itself. What
we can't tell keeps its $, so the rest of the guard knows that it isn't clear.
"""
import itertools
import os
import re
import shlex
from pathlib import Path
from typing import NamedTuple

from common.shell import program

OPEN, CLOSE = "\ue000", "\ue001"  # around a variable in a word: name|.property
REFERENCE = re.compile(f"{OPEN}([^|]*)\\|([^{CLOSE}]*){CLOSE}")
VARIABLE = re.compile(r"\$(?:\{([^}]+)\}|((?:\w+:)?\w+|[?$^]))")
PATHS = {"temp", "tmp", "userprofile", "appdata", "localappdata", "programdata", "homedrive", "homepath", "systemroot"}  # in $env:, safe to show
MOST_WORDS = 500
DEPTH = 10
SHELLS = ("powershell", "pwsh", "cmd")
UNKNOWN_FILTER = ["-unknown"]  # find_tests doesn't know it either, so it counts as "part of this folder"

ALIASES = {
    "remove-item": "ri rm rmdir del erase rd", "get-childitem": "gci ls dir", "get-item": "gi", "clear-content": "clc", "set-content": "sc", "add-content": "ac",
    "move-item": "mi mv move", "copy-item": "cpi cp copy", "rename-item": "rni ren", "set-location": "sl cd chdir", "push-location": "pushd", "pop-location": "popd",
    "get-content": "gc cat type", "foreach-object": "% foreach", "where-object": "? where", "select-object": "select", "sort-object": "sort", "invoke-expression": "iex",
    "start-process": "saps start", "new-item": "ni", "get-location": "gl pwd", "resolve-path": "rvpa", "write-output": "echo write", "invoke-command": "icm", "tee-object": "tee",
    "invoke-webrequest": "iwr", "invoke-restmethod": "irm",
}
ALIASES = {alias: name for name, aliases in ALIASES.items() for alias in aliases.split()}
COMMON = "erroraction ea errorvariable ev warningaction wa informationaction outvariable ov encoding stream credential".split()
FILTERS = ["filter", "include", "exclude"]
VALUES = {  # parameters with a value, and the order of those without a name
    "remove-item": (["path", "literalpath", *FILTERS], ["path"]), "get-childitem": (["path", "literalpath", *FILTERS, "depth", "attributes"], ["path", "filter"]),
    "get-item": (["path", "literalpath", *FILTERS], ["path"]), "clear-content": (["path", "literalpath", *FILTERS], ["path"]),
    "set-content": (["path", "literalpath", "value", *FILTERS], ["path", "value"]), "add-content": (["path", "literalpath", "value", *FILTERS], ["path", "value"]),
    "out-file": (["filepath", "literalpath", "inputobject", "width"], ["filepath"]), "tee-object": (["filepath", "literalpath", "variable", "inputobject"], ["filepath"]),
    "move-item": (["path", "literalpath", "destination", *FILTERS], ["path", "destination"]), "copy-item": (["path", "literalpath", "destination", *FILTERS], ["path", "destination"]),
    "rename-item": (["path", "literalpath", "newname"], ["path", "newname"]), "new-item": (["path", "name", "itemtype", "type", "value", "target"], ["path"]),
    "set-location": (["path", "literalpath"], ["path"]), "push-location": (["path", "literalpath"], ["path"]), "get-content": (["path", "literalpath", "totalcount", "tail", "head", "delimiter"], ["path"]),
    "join-path": (["path", "childpath", "additionalchildpath"], ["path", "childpath", "additionalchildpath"]), "resolve-path": (["path", "literalpath"], ["path"]),
    "convert-path": (["path", "literalpath"], ["path"]), "select-object": (["property", "expandproperty", "first", "last", "skip", "index", "excludeproperty"], ["property"]),
    "start-process": (["filepath", "argumentlist", "workingdirectory", "verb", "windowstyle"], ["filepath", "argumentlist"]), "invoke-expression": (["command"], ["command"]),
    "invoke-sqlcmd": (["query", "inputfile", "database", "serverinstance", "connectionstring", "username", "password"], ["query"]), "write-output": (["inputobject"], ["inputobject"]),
    "split-path": (["path", "literalpath"], ["path"]), "compress-archive": (["path", "literalpath", "destinationpath", "compressionlevel"], ["path", "destinationpath"]),
    "send-mailmessage": (["to", "from", "subject", "body", "attachments", "smtpserver", "cc", "bcc", "port"], ["to", "subject", "body"]),
}
WEB = ["uri", "method", "body", "infile", "headers", "form", "outfile", "contenttype", "useragent", "timeoutsec", "sessionvariable", "websession", "token", "authentication"]
VALUES |= {"start-bitstransfer": (["source", "destination", "transfertype", "displayname", "description", "credential", "priority"], ["source", "destination"]), "invoke-webrequest": (WEB, ["uri"]), "invoke-restmethod": (WEB, ["uri"])}
SWITCHES = "recurse force confirm whatif append noclobber file directory hidden readonly system name nonewline asbytestream raw leaf parent unique wait nonewwindow passthru verbose debug".split()
KEYWORDS = {"if", "elseif", "else", "while", "do", "until", "try", "catch", "finally", "switch", "begin", "process", "end", "param", "function", "filter", "return", "throw", "exit"}


class Word(str):
    bare = True  # False if it was in quotes


class Block(NamedTuple):
    kind: str   # ( or @ for a list, { for code, # for a table
    text: str
    glued: bool  # right after a word, as in a call of a method


class Redirect(NamedTuple):
    operator: str


class Listing(NamedTuple):
    """Files that Get-ChildItem finds, as the arguments of find. Several filters stand for several searches."""
    starts: list
    tests: list

    def filtered(self, tests):
        return Listing(self.starts, [[*before, *more] for before in self.tests for more in tests])


def closing(text, start, end):
    """The position of the bracket that closes the one before start."""
    begin, depth, i = {")": "(", "}": "{"}[end], 1, start
    while i < len(text):
        c = text[i]
        if c == "`":
            i += 1
        elif c in "'\"":
            i = quoted(text, i)[1] - 1
        elif c == "#" and text[i - 1].isspace():
            i = text.find("\n", i) if "\n" in text[i:] else len(text)
        elif c in (begin, end):
            depth += 1 if c == begin else -1
            if not depth:
                return i
        i += 1
    return len(text)


def reference(name, rest=""):
    name = re.sub(r"^(script|global|local|private|using):", "", name.lower())
    return f"{OPEN}{name}|{rest.lower()}{CLOSE}"


def variable(text, i, properties, nested):
    """(the variable at this position, where it ends)"""
    if text.startswith("$(", i):
        stop = closing(text, i + 2, ")")
        inner = text[i + 2:stop].strip()
        if simple := re.fullmatch(r"\$(\w+)((?:\.\w+)*)", inner):
            return reference(simple[1], simple[2]), stop + 1
        nested.append(inner)
        return reference("("), stop + 1
    found = VARIABLE.match(text, i)
    if not found:
        return "$", i + 1
    rest = re.compile(r"(?:\.\w+|\[[^\]]*\])*").match(text, found.end())[0] if properties else ""
    return reference(found[1] or found[2], rest), found.end() + len(rest)


def quoted(text, i, nested=None):
    """(a text in quotes that starts at this position, where it ends)"""
    nested = [] if nested is None else nested
    quote, here = text[i], text[i - 1:i] == "@" and re.compile(r"['\"][ \t]*\r?\n").match(text, i)
    if here:
        stop = text.find(f"\n{quote}@", here.end() - 1)
        inner, after = (text[here.end():stop], stop + 3) if stop >= 0 else (text[here.end():], len(text))
        return (inner if quote == "'" else expand(inner, nested)), after
    word, i = "", i + 1
    while i < len(text):
        c = text[i]
        if c == quote:
            if text[i + 1:i + 2] != quote:
                return word, i + 1
            word, i = word + quote, i + 2
        elif c == "`" and quote == '"':
            word, i = word + {"n": "\n", "t": "\t", "r": "", "0": ""}.get(text[i + 1:i + 2], text[i + 1:i + 2]), i + 2
        elif c == "$" and quote == '"':
            part, i = variable(text, i, False, nested)
            word += part
        else:
            word, i = word + c, i + 1
    return word, i


def expand(text, nested):
    word, i = "", 0
    while i < len(text):
        if text[i] == "$":
            part, i = variable(text, i, False, nested)
        else:
            part, i = text[i], i + 1
        word += part
    return word


def read(text):
    """(statements, commands inside of $(...)). A statement is a list of commands with | in between, a command a list of arguments,
    and an argument a list of words and blocks that had commas in between."""
    statements, commands, command, nested = [], [], [], []
    comma, called, i = False, False, 0

    def add(part):
        nonlocal comma
        if comma and command and isinstance(command[-1], list):
            command[-1].append(part)
        else:
            command.append([part])
        comma = False

    def end(piped=False):
        nonlocal commands, command
        if command:
            commands.append(command)
        command = []
        if not piped and commands:
            statements.append(commands)
            commands = []

    while i < len(text):
        c, pair = text[i], text[i:i + 2]
        if pair == "`\n" or text[i:i + 3] == "`\r\n":
            i = text.index("\n", i) + 1
        elif c == "\n":
            if not comma and (command or not commands):  # after a comma or | the command goes on
                end()
            i += 1
        elif c.isspace():
            i += 1
        elif pair == "<#":
            i = text.find("#>", i) + 2 if "#>" in text[i:] else len(text)
        elif c == "#":
            i = text.find("\n", i) if "\n" in text[i:] else len(text)
        elif c == ";" or pair in ("&&", "||"):
            end()
            i += 1 if c == ";" else 2
        elif c == "|":
            end(piped=True)
            i += 1
        elif c == ",":
            comma, i = True, i + 1
        elif c == "&":  # & "C:/Program Files/Git/git.exe" status
            called, i = True, i + 1
        elif operator := re.compile(r"(?:\d|\*)?>>?(&\d)?").match(text, i):
            if not operator[1]:
                command.append(Redirect(operator[0]))
            i = operator.end()
        elif c in "({" or pair in ("@(", "@{"):
            start = i + (2 if c == "@" else 1)
            stop = closing(text, start, ")" if text[start - 1] == "(" else "}")
            add(Block({"({": c, "@(": "@", "@{": "#"}.get(pair if c == "@" else "({", c), text[start:stop], i > 0 and not text[i - 1].isspace() and bool(command) and text[i - 1] not in "|;,=({"))
            i = stop + 1
        elif c in ")}":
            i += 1
        else:
            word, bare, start = "", True, i
            while i < len(text) and not text[i].isspace() and text[i] not in ";|,(){}":
                c = text[i]
                if c in "'\"" or text[i:i + 2] in ("@'", '@"'):
                    bare = bare and bool(word)
                    part, i = quoted(text, i + (c == "@"), nested)
                    word += part
                elif c == "`":
                    word, i = word + text[i + 1:i + 2], i + 2
                elif c == "$":
                    part, i = variable(text, i, True, nested)
                    word = part if re.fullmatch(r"(\[[\w.\[\]]+\])+", word) else word + part  # [string]$name
                elif c == "=" and REFERENCE.fullmatch(word):
                    break
                elif c == ">" and word:
                    break
                else:
                    word, i = word + c, i + 1
                    if word == "=" and i - start == 1 and command and REFERENCE.fullmatch(str(command[-1][0])):
                        break
            word = Word(word)
            word.bare, called = bare or called, False
            add(word)
    end()
    return statements, nested


class Translator:
    def __init__(self, known=None, depth=0):
        self.known = dict(known or {})  # variable: list of words, or a Listing
        self.texts = {}                 # variable: the code it was set with, to understand filters on dates
        self.files = {}                 # variable: the files that it was read from
        self.edited = set()             # files that the command reads first
        self.depth, self.lines = depth, []

    def emit(self, *words, before=None):
        line = " ".join(shlex.quote(self.show(word)) for word in words)
        self.lines.append(f"{before} | {line}" if before else line)

    @staticmethod
    def show(word):
        """A word with the variables that we don't know written as $name."""
        return REFERENCE.sub(lambda found: {"pwd": "$PWD", "home": "$HOME"}.get(found[1]) or "$" + re.sub(r"\W", "_", found[1]), str(word))

    # Values ---------------------------------------------------------------------------------------

    def resolve(self, name, rest):
        if name.startswith("env:"):
            value = os.environ.get(name[4:].upper()) if name[4:] in PATHS and not rest else None
            return [value] if value else None
        value = self.known.get("_" if name == "psitem" else name)
        if rest in ("", ".fullname", ".pspath", ".path") or rest == ".name" and isinstance(value, Listing):
            return value
        return None

    def word(self, word):
        """What a word stands for: a list of words, or a Listing."""
        found = list(REFERENCE.finditer(word))
        if len(found) == 1 and found[0][0] == word:
            value = self.resolve(found[0][1], found[0][2])
            return [str(word)] if value is None else value
        parts = [[]]
        at = 0
        for reference in found:
            value = self.resolve(reference[1], reference[2])
            parts += [[word[at:reference.start()]], value if isinstance(value, list) and value else [reference[0]]]
            at = reference.end()
        parts = [part for part in (*parts, [word[at:]]) if part]
        if sum(len(part) > 1 for part in parts) > 1 or max(map(len, parts)) > MOST_WORDS:
            return [str(word)]
        return ["".join(choice) for choice in itertools.product(*parts)]

    def value(self, argument):
        """What an argument stands for. A word with a variable that isn't known stays as it is."""
        found = []
        for part in argument:
            value = self.word(part) if isinstance(part, str) else self.block(part)
            if isinstance(value, Listing):
                return value
            found += value
        return found

    def block(self, block):
        if block.kind in "{#" or self.depth > DEPTH:
            return [reference("(")]
        statements, _ = read(block.text)
        found = []
        self.depth += 1
        values = [self.result(commands) for commands in statements]
        self.depth -= 1
        for value in values:
            if value is None or isinstance(value, Listing):
                return value or [reference("(")]
            found += value
        return found

    def result(self, commands):
        """What a pipeline returns, or None if we can't tell."""
        value = None
        for command in commands:
            value = self.returns(command, value)
            if value is None:
                return None
        return value

    def returns(self, command, source):
        arguments = [part for part in command if isinstance(part, list)]
        first = arguments[0][0] if arguments else None
        if not isinstance(first, Word) or not first.bare or REFERENCE.match(first):
            return self.value(arguments[0]) if len(arguments) == 1 else None  # more than one is a calculation
        name = self.name(first)
        given = self.parameters(name, arguments[1:])
        paths = self.paths(given)
        if name == "get-childitem":
            return self.listing(given, paths or ["."])
        if name in ("get-item", "resolve-path", "convert-path"):
            return paths or source
        if name == "get-location":
            return [reference("pwd")]
        if name == "join-path":
            parts = [self.value(given[key]) for key in ("path", "childpath", "additionalchildpath") if key in given]
            return ["/".join(words) for words in itertools.product(*parts)] if parts and not any(isinstance(part, Listing) for part in parts) else None
        if name == "split-path" and paths and "leaf" not in given:
            return [os.path.dirname(path) or "." if not REFERENCE.search(path) else path for path in paths]
        if name == "sort-object":
            return source
        if name == "select-object" and source is not None:
            return source.filtered([UNKNOWN_FILTER]) if isinstance(source, Listing) and {"first", "last", "skip", "index"} & set(given) else source
        if name == "where-object" and isinstance(source, Listing):
            return source.filtered([self.condition(arguments[1:])])
        if name == "write-output":
            return [word for argument in arguments[1:] for word in self.value(argument)]
        return None

    def condition(self, arguments):
        """The filter of Where-Object as tests for find."""
        code = next((argument[0].text for argument in arguments if isinstance(argument[0], Block) and argument[0].kind == "{"), None)
        if code is None:
            code = " ".join(f"'{part}'" if isinstance(part, Word) and not part.bare else f"({part.text})" if isinstance(part, Block) else str(part) for argument in arguments for part in argument)
            code = f"$_.{code}"
        code = re.sub(r"\$(\w+)", lambda found: self.texts.get(found[1].lower(), found[0]), code)
        tests = []
        for part in re.split(r"(?i)\s-and\s", code):
            part = part.strip().strip("()").strip() if not re.search(r"\bGet-Date\b", part) else part.strip()
            if found := re.fullmatch(r"(?i)\$_\.(?:Name|BaseName) -(not)?like ['\"]([^'\"$]+)['\"]", part):
                tests += ["!"] * bool(found[1]) + ["-name", found[2]]
            elif found := re.fullmatch(r"(?i)\$_\.Extension -(eq|ne) ['\"]([^'\"$]+)['\"]", part):
                tests += ["!"] * (found[1].lower() == "ne") + ["-name", f"*{found[2]}"]
            elif found := re.fullmatch(r"(?i)\$_\.Name -(eq|ne) ['\"]([^'\"$]+)['\"]", part):
                tests += ["!"] * (found[1].lower() == "ne") + ["-name", found[2]]
            elif found := re.fullmatch(r"(?i)\(*\$_\.LastWriteTime -l[te] \(*Get-Date\)*\.AddDays\(-(\d+)\)+", part):
                tests += ["-mtime", f"+{int(found[1]) - 1}"]
            elif re.fullmatch(r"(?i)(!|-not )\s*\(?\$_\.PSIsContainer", part):
                tests += ["-type", "f"]
            else:
                return UNKNOWN_FILTER
        return tests

    def listing(self, given, paths):
        """Get-ChildItem as a search. A pattern at the end of a path is a filter, like logs/*.log."""
        if isinstance(paths, Listing):
            return paths
        depth = self.value(given["depth"])[0] if "depth" in given else None
        tests = [] if "recurse" in given and depth is None else ["-maxdepth", str(int(depth) + 1) if depth and depth.isdigit() else "1"]
        tests += ["-type", "f"] if "file" in given else ["-type", "d"] if "directory" in given else []
        for pattern in self.words(given.get("exclude")):
            tests += ["!", "-name", pattern]
        if "attributes" in given or "hidden" in given or "readonly" in given:
            tests += UNKNOWN_FILTER
        patterns = self.words(given.get("filter")) + self.words(given.get("include"))
        starts = list(paths)
        if len(starts) == 1 and not REFERENCE.search(starts[0]) and (found := re.fullmatch(r"(?:(.*)[\\/])?([^\\/]*[*?][^\\/]*)", starts[0])):
            starts = [found[1] or "."]
            patterns += [] if found[2] in ("*", "*.*") else [found[2]]
        return Listing(starts, [[*tests, "-name", pattern] for pattern in patterns] or [tests])

    def words(self, argument):
        value = self.value(argument) if argument else []
        return value if isinstance(value, list) else []

    # Parameters -----------------------------------------------------------------------------------

    @staticmethod
    def name(word):
        """The full name of a cmdlet, or the program as it was written."""
        last = re.split(r"[\\/]", word.lower())[-1]
        if last != word.lower() and not re.fullmatch(r"[a-z]+-[a-z]+", last):
            return program(word) if program(word) in SHELLS else word
        return ALIASES.get(last, last.removesuffix(".exe"))

    def parameters(self, name, arguments):
        """{parameter: argument}. PowerShell accepts the start of a name, such as -r for -Recurse."""
        valued, order = VALUES.get(name, ([], []))
        given, free, i = {}, [], 0
        while i < len(arguments):
            argument, i = arguments[i], i + 1
            word = argument[0]
            if not (isinstance(word, Word) and word.bare and re.match(r"-[A-Za-z]", word)):
                free.append(argument)
                continue
            short, colon, value = word[1:].partition(":")
            short = {"lp": "literalpath", "pspath": "literalpath", "ad": "directory", "af": "file", "rf": "recurse", "fr": "recurse", "f": "force"}.get(short.lower(), short.lower())
            full = next((option for option in (*valued, *SWITCHES, *COMMON) if option == short), None) or next((option for option in (*valued, *SWITCHES, *COMMON) if option.startswith(short)), short)
            if colon and value:
                if REFERENCE.sub(lambda found: found[1], value) != "false":
                    given[full] = [Word(value)]
            elif full in valued or full in COMMON:
                if i < len(arguments):
                    given[full], i = arguments[i], i + 1
            else:
                given[full] = [Word("")]
        for option in order:
            if option not in given and not (option == "path" and "literalpath" in given) and free:
                given[option] = free.pop(0)
        given["rest"] = free
        return given

    def paths(self, given):
        """The files of -Path, without other drives such as Env: and the registry. A Listing if it is a search."""
        value = self.value(given.get("literalpath") or given.get("path") or given.get("filepath") or [])
        if isinstance(value, Listing):
            return value
        value = [re.sub(r"(?i)^(microsoft\.powershell\.core\\)?filesystem::", "", word) for word in value]
        return [word for word in value if word and not re.match(r"(?i)(\w{2,}:|registry::)", word)]

    # Commands -------------------------------------------------------------------------------------

    def run(self, text):
        """Translate a text, and return it as lines of Bash."""
        if self.depth > DEPTH:
            return self.lines
        statements, nested = read(text)
        for inner in nested:
            self.inner(inner)
        for commands in statements:
            self.statement(commands)
        return self.lines

    def inner(self, text):
        """Something in brackets, with the variables we know so far."""
        self.depth += 1
        self.run(text)
        self.depth -= 1

    def statement(self, commands):
        first = commands[0]
        arguments = [part for part in first if isinstance(part, list)]
        word = arguments[0][0] if arguments else None
        if isinstance(word, Word) and len(arguments) > 1 and (name := REFERENCE.fullmatch(word)) and not name[2] and arguments[1][0] in ("=", "+="):
            self.assign(name[1], arguments[1][0], [[part for part in first if part not in (arguments[0], arguments[1])], *commands[1:]])
        elif isinstance(word, Word) and word.bare and word.lower() == "foreach" and len(arguments) > 1 and isinstance(arguments[1][0], Block) and arguments[1][0].kind == "(":
            self.loop(arguments)
        elif isinstance(word, Word) and word.bare and word.lower() in KEYWORDS:
            for argument in arguments[1:]:
                for part in argument:
                    if isinstance(part, Block) and word.lower() != "param":
                        self.inner(part.text)
            rest = [argument for argument in arguments[1:] if not isinstance(argument[0], Block)]
            if word.lower() == "return" and rest:
                self.pipeline([rest, *commands[1:]])
        else:
            self.pipeline(commands)

    def assign(self, name, operator, commands):
        commands = [command for command in commands if command]
        self.known.pop(name, None)
        if not commands:
            return
        value = self.result(commands) if operator == "=" else None
        if value is not None:
            self.known[name] = value
        text = " ".join(f"({part.text})" if isinstance(part, Block) else str(part) for command in commands for argument in command if isinstance(argument, list) for part in argument)
        self.texts[name] = re.sub(r"\s*([.()])\s*", r"\1", text)
        self.files[name] = [path for command in commands for path in self.reads(" ".join(f"({part.text})" if isinstance(part, Block) else f"'{part}'" if not part.bare else str(part)
                                                                                         for argument in command if isinstance(argument, list) for part in argument))]
        self.pipeline(commands)

    def loop(self, arguments):
        found = re.match(r"(?is)\s*\$(\w+)\s+in\s+(.*)", arguments[1][0].text)
        if found:
            value = self.block(Block("(", found[2], False))
            self.known[found[1].lower()] = value
            self.inner(found[2])
        for argument in arguments[2:]:
            if isinstance(argument[0], Block):
                self.inner(argument[0].text)

    def pipeline(self, commands):
        source, before = None, None
        for command in commands:
            redirects = [(part.operator, command[i + 1]) for i, part in enumerate(command[:-1]) if isinstance(part, Redirect) and isinstance(command[i + 1], list)]
            arguments = [part for i, part in enumerate(command) if isinstance(part, list) and not (i and isinstance(command[i - 1], Redirect))]
            if arguments:
                before = self.command(arguments, source, before)
                source = self.returns(arguments, source)
            for operator, target in redirects:
                for path in self.words(target):
                    if path != reference("null"):
                        self.emit("tee", *["-a"] * (">>" in operator), path, before=before if before and before.startswith("echo ") else None)

    def command(self, arguments, source, before):
        """Write one command as Bash. Returns what it gives to the next one, as Bash too."""
        first = arguments[0][0]
        for argument in arguments:
            for part in argument:
                if isinstance(part, Block) and part.kind in "(@":
                    self.inner(part.text)
        if self.method(arguments):
            return None
        if isinstance(first, Block):
            if first.kind == "{":  # & { ... }
                self.inner(first.text)
            return None
        if not first.bare or REFERENCE.match(first) and len(arguments) == 1:
            text = self.value(arguments[0])
            return None if isinstance(text, Listing) else f"echo {shlex.quote(self.show(chr(10).join(text)))}"
        name = self.name(first)
        translate = getattr(self, "do_" + name.replace("-", "_"), None) if re.fullmatch(r"[a-z]+(-[a-z]+)?", name) else None
        if translate:
            return translate(self.parameters(name, arguments[1:]), arguments[1:], source, before)
        if name in SHELLS:
            return self.shell(name, arguments[1:])
        if re.match(r"[-\d]", first) or any(isinstance(argument[0], Block) and argument[0].glued for argument in arguments):
            return None  # a calculation, or a method that changes no files
        values = [self.value(argument) for argument in arguments]
        words = [word for value in values for word in ([reference("_")] if isinstance(value, Listing) else value)]
        if words:
            self.emit(*words, before=before)
        return None

    def method(self, arguments):
        """Calls such as [IO.File]::Delete('a.txt') and $file.Delete()."""
        for earlier, argument, following in zip([None, *arguments], arguments, [*arguments[1:], None]):
            word, block = argument[-1], following[0] if following else None
            if not (isinstance(word, Word) and word.bare and isinstance(block, Block) and block.glued):
                continue
            if found := re.search(r"(?i)\.?(Upload(?:File|String|Data|Values)(?:Async|TaskAsync)?|(?:Post|Put)(?:AsJson)?Async)\ue001?$", word):
                self.web_client(found[1], block)
                return True
            if found := re.search(r"(?i)\[(?:System\.)?IO\.(File|Directory)\]::(Delete|Move|WriteAll\w+|Create)$", word):
                statements, _ = read(block.text)
                given = statements[0][0][0] if statements else []
                paths = self.words(given[:1])
                if found[2].lower() == "delete":
                    self.emit("rm", "-r", *paths)
                elif found[2].lower() == "move":
                    self.emit("mv", "-n", *self.words(given[:2]))
                elif found[1].lower() == "file" and paths:
                    computed = len(given) > 1 and not (isinstance(given[1], Word) and not given[1].bare and not REFERENCE.search(given[1]))
                    self.emit("tee", *["-a"] * bool(computed and set(paths) & self.edited), *paths)
                return True
            if (found := REFERENCE.fullmatch(word)) and found[2].endswith(".delete"):
                self.delete(self.known.get("_" if found[1] == "psitem" else found[1]) or [str(word)], {"recurse": True})
                return True
            if re.search(r"(?i)\[(?:System\.)?IO\.File\]::ReadAll\w+$", word):
                statements, _ = read(block.text)
                self.edited.update(self.words(statements[0][0][0][:1]) if statements else [])
                return True
            if earlier and isinstance(earlier[0], Block) and word.lower() == ".delete":  # (Get-Item a.txt).Delete()
                self.delete(self.block(earlier[0]), {"recurse": True})
                return True
        return False

    def delete(self, paths, given):
        filters = {"filter", "include", "exclude"} & set(given)
        if filters and not isinstance(paths, Listing):
            paths = self.listing(given, paths)
        if isinstance(paths, Listing):
            for tests in paths.tests:
                self.emit("find", *paths.starts, *tests, "-delete")
        elif paths:
            self.emit("rm", *["-r"] * ("recurse" in given), *paths)

    def do_remove_item(self, given, arguments, source, before):
        if "whatif" in given:
            return
        if "path" in given or "literalpath" in given:
            self.delete(self.paths(given), given)
        else:
            self.delete([reference("_")] if source is None else source, given)

    def targets(self, given, source):
        """The files for commands that don't search. A search becomes its folder, as something that isn't clear."""
        value = self.paths(given) if {"path", "literalpath", "filepath"} & set(given) else source
        return [reference("_")] if value is None or isinstance(value, Listing) else value

    def do_clear_content(self, given, arguments, source, before):
        if "whatif" not in given:
            self.emit("truncate", "-s", "0", *self.targets(given, source))

    def write(self, given, source, before, computed):
        """A file that gets new content. If the command read it first, it is an edit and most of it stays."""
        if "whatif" in given or "noclobber" in given:
            return
        for path in self.targets(given, None):
            keeps = "append" in given or path in self.edited and computed
            self.emit("tee", *["-a"] * keeps, path, before=before if before and before.startswith(("cat ", "echo ")) else None)

    def do_set_content(self, given, arguments, source, before):
        value = given.get("value")
        self.write(given, source, before or self.typed(given), value is None or any(isinstance(part, Block) or REFERENCE.search(part) for part in value))

    def do_out_file(self, given, arguments, source, before):
        self.write(given, source, before, True)

    def do_tee_object(self, given, arguments, source, before):
        if "filepath" in given or "literalpath" in given:
            self.write(given, source, before, True)

    def do_add_content(self, given, arguments, source, before):
        self.write({**given, "append": True}, source, before or self.typed(given), True)

    def typed(self, given):
        """The text in -Value, as something that Bash prints."""
        words = self.words(given.get("value"))
        return f"echo {shlex.quote(self.show(chr(10).join(words)))}" if words and not any(map(REFERENCE.search, words)) else None

    def do_new_item(self, given, arguments, source, before):
        kind = "".join(self.words(given.get("itemtype") or given.get("type"))).lower()
        paths = self.targets(given, source)
        if "name" in given and given["name"] != [""]:
            paths = [f"{path}/{name}" for path in (paths if "path" in given else ["."]) for name in self.words(given["name"])]
        if kind.startswith("dir"):
            self.emit("mkdir", "-p", *paths)
        elif kind in ("", "file"):
            self.emit("tee", *["-a"] * ("force" not in given), *paths)

    def do_get_content(self, given, arguments, source, before):
        paths = self.paths(given)
        if isinstance(paths, Listing) or not paths:
            return None
        self.edited.update(paths)
        return " ".join(["cat", *(shlex.quote(self.show(path)) for path in paths)])

    def transfer(self, name, given, source):
        if "whatif" in given:
            return
        sources = self.targets(given, source)
        for target in self.words(given.get("destination")) or ["."]:
            self.emit(name, *["-r"] * (name == "cp" and "recurse" in given), *["-n"] * (name == "mv" and "force" not in given), *sources, target)

    def do_move_item(self, given, arguments, source, before):
        self.transfer("mv", given, source)

    def do_copy_item(self, given, arguments, source, before):
        self.transfer("cp", given, source)

    def do_rename_item(self, given, arguments, source, before):
        for path, name in zip(self.targets(given, source), self.words(given.get("newname"))):
            self.emit("mv", "-n", path, re.sub(r"[^\\/]*$", lambda _: name, path.rstrip("\\/"), count=1))

    def do_set_location(self, given, arguments, source, before):
        paths = self.paths(given)
        self.emit("cd", *(paths[:1] if isinstance(paths, list) and paths else [reference("_")]))

    def do_push_location(self, given, arguments, source, before):
        self.do_set_location(given, arguments, source, before)
        self.lines[-1] = re.sub(r"^cd", "pushd", self.lines[-1])

    def do_pop_location(self, given, arguments, source, before):
        self.emit("popd")

    def do_foreach_object(self, given, arguments, source, before):
        earlier = self.known.pop("_", None)
        if source is not None:
            self.known["_"] = source
        self.files["_"] = shlex.split(before)[1:] if before and before.startswith("cat ") and "|" not in before else []
        for argument in arguments:
            for part in argument:
                if isinstance(part, Block) and part.kind == "{":
                    self.inner(part.text)
        self.known.pop("_", None)
        if earlier is not None:
            self.known["_"] = earlier

    def nothing(self, given, arguments, source, before):
        return None

    do_get_childitem = do_get_item = do_sort_object = do_select_object = do_where_object = do_join_path = do_resolve_path = nothing
    do_get_location = do_convert_path = do_split_path = do_test_path = do_write_host = do_get_date = nothing

    def do_write_output(self, given, arguments, source, before):
        return " ".join(["echo", *(shlex.quote(self.show(word)) for argument in arguments for word in self.words(argument))])

    def do_invoke_expression(self, given, arguments, source, before):
        for text in self.words(given.get("command")):
            self.inner(self.show(text))

    def do_invoke_command(self, given, arguments, source, before):
        self.do_foreach_object(given, arguments, source, before)

    def do_invoke_sqlcmd(self, given, arguments, source, before):
        database = self.words(given.get("database"))
        self.emit("psql", *["-d", *database[:1]] * bool(database), *(word for text in self.words(given.get("query")) for word in ("-c", text)),
                  *(word for file in self.words(given.get("inputfile")) for word in ("-f", file)))

    def do_invoke_webrequest(self, given, arguments, source, before):
        """As curl, with what -Body is made of. A table with headers or fields is read as text."""
        words = ["curl"]
        for name in ("uri", "body", "headers", "form"):  # "https://x.test?d=$text", or @{d=$text}
            for part in given.get(name, []):
                inside = re.findall(r"\$\{?(\w+)", part.text) if isinstance(part, Block) else [found[1] for found in REFERENCE.finditer(part) if found[0] != part]
                words += [word for variable in inside for file in self.files.get(variable.lower(), []) for word in ("-d", f"@{file}")]
        for name, option in (("body", "--data-raw"), ("headers", "-H"), ("form", "--data-raw"), ("token", "--oauth2-bearer")):
            for part in given.get(name, []):
                if isinstance(part, Block) and part.kind == "#":
                    words += [option, REFERENCE.sub(r"$\1", expand(part.text, []))]
                elif isinstance(part, Block) and (files := self.reads(part.text)):
                    words += [word for file in files for word in ("-d", f"@{file}")]
                elif isinstance(part, str) and (found := REFERENCE.fullmatch(part)) and self.files.get(found[1]):
                    words += [word for file in self.files[found[1]] for word in ("-d", f"@{file}")]
                else:
                    words += [word for text in (self.word(part) if isinstance(part, str) else self.block(part)) if isinstance(text, str) for word in (option, text)]
        for file in self.words(given.get("infile")):
            words += ["-T", file]
        self.emit(*words, *self.words(given.get("uri")))

    do_invoke_restmethod = do_invoke_webrequest

    def do_start_bitstransfer(self, given, arguments, source, before):
        if "".join(self.words(given.get("transfertype"))).lower().startswith("upload"):
            self.emit("curl", *(word for file in self.words(given.get("source")) for word in ("-T", file)), *self.words(given.get("destination")))

    def web_client(self, method, block):
        """A method that uploads a file or a text. The address comes first, and what is sent comes last."""
        statements, _ = read(block.text)
        parts = statements[0][0][0] if statements and statements[0][0] else []
        if len(parts) < 2:
            return
        address, last, words = parts[0], parts[-1], []
        name = REFERENCE.fullmatch(last) if isinstance(last, str) else None
        if method.lower().startswith("uploadfile"):
            words = [word for file in self.words([last]) for word in ("-T", file)]
        elif files := self.files.get(name[1], []) if name else self.reads(block.text):
            words = [word for file in files for word in ("-d", f"@{file}")]
        elif isinstance(last, str):
            words = ["--data-raw", *self.words([last])[:1]]
        self.emit("curl", *words, *self.words([address])[:1])

    def reads(self, text):
        """The files that a part of the command reads, as in (Get-Content .env -Raw)."""
        found = []
        for commands in read(text)[0]:
            for command in commands:
                arguments = [part for part in command if isinstance(part, list)]
                if arguments and isinstance(arguments[0][0], Word) and self.name(arguments[0][0]) == "get-content":
                    paths = self.paths(self.parameters("get-content", arguments[1:]))
                    found += paths if isinstance(paths, list) else []
        return found + [path for name in re.findall(r"ReadAll\w+\s*\(\s*['\"]([^'\"]+)", text) for path in [name]]

    def do_compress_archive(self, given, arguments, source, before):
        self.emit("zip", "-r", *self.words(given.get("destinationpath")), *self.targets(given, source))

    def do_send_mailmessage(self, given, arguments, source, before):
        self.emit("mail", "-s", " ".join(self.words(given.get("subject"))), *(word for file in self.words(given.get("attachments")) for word in ("-a", file)),
                  *(["--body", " ".join(self.words(given["body"]))] if "body" in given else []), *self.words(given.get("to")))

    def do_start_process(self, given, arguments, source, before):
        start, rest = self.words(given.get("filepath")), self.words(given.get("argumentlist"))
        self.external([*start, *(word for text in rest for word in text.split())])

    def external(self, words):
        if words and program(words[0]) in SHELLS:
            self.shell(program(words[0]), [[Word(word)] for word in words[1:]])
        elif words:
            self.emit(*words)

    def shell(self, name, arguments):
        """powershell -Command "..." and cmd /c "..."."""
        words = [word for argument in arguments for word in (["{" + part.text + "}" for part in argument if isinstance(part, Block)] or self.words(argument))]
        self.lines += inside(name, [self.show(word) for word in words], self.depth + 1)


def inside(name, words, depth=0):
    """The lines of Bash for what powershell or cmd is asked to run."""
    if depth > DEPTH:
        return []
    if name == "cmd":
        start = next((i for i, word in enumerate(words) if re.fullmatch(r"/{1,2}[ck]", word.lower())), None)
        return cmd(" ".join(words[start + 1:])) if start is not None else []
    for i, word in enumerate(words):
        if re.fullmatch(r"-f(i(le?)?)?", word.lower()):
            return [" ".join(map(shlex.quote, words[i + 1:]))]
        if re.fullmatch(r"-c(o(m(m(a(nd?)?)?)?)?)?", word.lower()):
            text = " ".join(words[i + 1:])
            return Translator(depth=depth).run(text[1:-1] if re.fullmatch(r"(?s)\{.*\}", text) else text)
        if not word.startswith("-") and (i == 0 or words[i - 1].lower() not in ("-executionpolicy", "-ep", "-ex", "-version", "-windowstyle", "-w", "-outputformat", "-inputformat")):
            return Translator(depth=depth).run(" ".join(words[i:])) if not word.lower().endswith(".ps1") else [" ".join(map(shlex.quote, words[i:]))]
    return []


def cmd(text):
    """The commands of cmd.exe that delete or replace files."""
    lines = []
    for part in re.split(r"\s*(?:&&?|\|\|?)\s*", text):
        words = [word.strip('"') for word in re.findall(r'(?:"[^"]*"|[^\s"])+', part)]
        if not words:
            continue
        name = words[0].lower()
        options, names = {word.lower() for word in words[1:] if re.fullmatch(r"/\w(:.*)?|/-y", word.lower())}, [word for word in words[1:] if not re.fullmatch(r"/\w(:.*)?|/-y", word.lower())]
        if name in ("del", "erase"):
            for path in names:
                folder, pattern = os.path.split(path.replace("\\", "/"))
                if "/s" in options:
                    lines.append(shlex.join(["find", folder or ".", "-name", pattern, "-type", "f", "-delete"]))
                else:
                    lines.append(shlex.join(["rm", path]))
        elif name in ("rd", "rmdir"):
            lines.append(shlex.join(["rm", *["-r"] * ("/s" in options), *names]))
        elif name in ("copy", "xcopy", "move", "ren", "rename"):
            lines.append(shlex.join([{"copy": "cp", "xcopy": "cp"}.get(name, "mv"), *names]))
        elif name == "cd":
            lines.append(shlex.join(["cd", *names[:1]]))
        else:
            lines.append(shlex.join(words))
    return lines


def to_bash(text, known=None):
    return "\n".join(Translator(known).run(text))


def script(path, text):
    """A .ps1 file as Bash."""
    return to_bash(text, {"psscriptroot": [str(Path(path).parent)], "pscommandpath": [str(path)]})


def as_bash(event):
    """The same event with Bash instead of PowerShell. Other events stay as they are."""
    if event.get("tool_name") != "PowerShell":
        return event
    given = event.get("tool_input") or {}
    return {**event, "tool_name": "Bash", "tool_input": {**given, "command": to_bash(str(given.get("command", "")))}}
