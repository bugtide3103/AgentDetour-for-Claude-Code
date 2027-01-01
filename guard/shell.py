"""Split a Bash command into the simple commands it runs.

This only reads the text. Variables and globs are not filled in: such a word keeps its $ or *, see is_unknown.
"""
import itertools
import os
import re
import tempfile
from pathlib import Path, PurePath

KEYWORDS = {"if", "then", "elif", "else", "do", "while", "until", "!", "{", "}", "time"}
WRAPPERS = {"sudo", "env", "command", "nohup", "exec", "builtin", "xargs", "timeout", "nice"}
SHELLS = {"sh", "bash", "zsh", "dash"}
WRAPPER_VALUES = {"sudo": {"-u", "-g", "-h", "-p", "-C"}, "nice": {"-n"}, "timeout": {"-s", "-k"}, "env": {"-u"},
                  "xargs": {"-n", "-I", "-P", "-d", "-L", "-s", "-a", "-E"}}  # options followed by a value
MOST_WORDS = 500


class Command(list):
    """The words of a simple command, and what goes in and out of it."""

    def __init__(self, words=(), like=None):
        super().__init__(words)
        self.redirects = list(like.redirects) if like else []  # (operator, file), such as (">", "out.txt")
        self.text = like.text if like else ""                  # the heredoc
        self.before = like.before if like else None            # the command that is piped into this one


def is_unknown(word):
    return bool(re.search(r"[$`*?{}\[\]]", word))


def program(word):
    return PurePath(word.replace("\\", "/")).name.lower().removesuffix(".exe")


def closing(text, start, end=")"):
    """The position of the bracket or backtick that closes the one before start."""
    depth, i = 1, start
    while i < len(text):
        c = text[i]
        if c == "\\":
            i += 1
        elif c == end:
            depth -= 1
            if not depth:
                return i
        elif c == "'" and end == ")":
            i = text.find("'", i + 1) if "'" in text[i + 1:] else len(text)
        elif c == "(" and end == ")":
            depth += 1
        i += 1
    return len(text)


def split(text):
    """(simple commands, texts of nested commands such as $(...))"""
    done, nested, words, word, heredocs, redirect = [], [], Command(), None, [], ""
    i = 0

    def end_word():
        nonlocal word, redirect
        if word is not None:
            if redirect:
                words.redirects.append((redirect, word))
            else:
                words.append(word)
            word, redirect = None, ""

    def end_command(piped=False):
        nonlocal words, redirect
        end_word()
        ended = words
        if words or words.redirects:
            done.append(words)
        words, redirect = Command(), ""
        words.before = ended if piped else None

    def substitution(at):
        """Read $(...) or `...`, and return its text and where it ends."""
        start = at + (2 if text[at] == "$" else 1)
        stop = closing(text, start, ")" if text[at] == "$" else "`")
        nested.append(text[start:stop])
        return text[at:stop + 1], stop + 1

    while i < len(text):
        c, pair = text[i], text[i:i + 2]
        if pair == "\\\n":
            i += 2
        elif c == "\\":
            word, i = (word or "") + text[i + 1:i + 2], i + 2
        elif c == "'":
            stop = text.find("'", i + 1)
            stop = len(text) if stop < 0 else stop
            word, i = (word or "") + text[i + 1:stop], stop + 1
        elif c == '"':
            word, i = word or "", i + 1
            while i < len(text) and text[i] != '"':
                if text[i] == "\\" and text[i + 1:i + 2] in tuple('"\\$`\n'):
                    word, i = word + text[i + 1].strip("\n"), i + 2
                elif text[i:i + 2] == "$(" or text[i] == "`":
                    part, i = substitution(i)
                    word += part
                else:
                    word, i = word + text[i], i + 1
            i += 1
        elif pair == "$(" or c == "`":
            part, i = substitution(i)
            word = (word or "") + part
        elif c == "#" and word is None:
            i = text.find("\n", i) if "\n" in text[i:] else len(text)
        elif c in "<>" or pair == "&>":
            if word is not None and word.isdigit():  # the 2 of 2>&1
                word = None
            end_word()
            heredoc = re.compile(r"""<<-?[ \t]*(["']?)([\w.-]+)\1""").match(text, i)
            if heredoc:
                heredocs.append((heredoc[2], words))
                i = heredoc.end()
            else:
                redirect = re.compile(r"[<>&|]+").match(text, i)[0]  # the next word is a file, not an argument
                i += len(redirect)
        elif c == "\n":
            end_command()
            i += 1
            for name, command in heredocs:
                stop = re.compile(rf"^\t*{re.escape(name)}[ \t]*$", re.MULTILINE).search(text, i)
                command.text = text[i:stop.start() if stop else len(text)]
                i = stop.end() if stop else len(text)
            heredocs = []
        elif c in ";&|()":
            end_command(piped=c == "|" and pair != "||" and text[i - 1:i] != "|")
            i += 1
        elif c.isspace():
            end_word()
            i += 1
        else:
            word, i = (word or "") + c, i + 1
    end_command()
    return done, nested


def simplify(words):
    """Drop what comes before the real program: keywords, NAME=value, and wrappers such as sudo or xargs."""
    while words:
        if words[0] in KEYWORDS or re.match(r"\w+=", words[0]):
            words = words[1:]
        elif program(words[0]) in WRAPPERS:
            start = next((i for i, w in enumerate(words) if program(w) == "git" or program(w) in SHELLS), None)
            if start is None:
                return words
            words = words[start:] + (["$(input)"] if program(words[0]) == "xargs" else [])
        else:
            break
    return words


def commands(text, depth=0):
    """Every simple command in the text as a list of words, including those in $(...) and bash -c "..."."""
    found, nested = split(text)
    for words in found:
        words = simplify(words)
        if not words:
            continue
        inner = None
        if program(words[0]) in SHELLS:
            inner = next((words[i + 1] for i, w in enumerate(words[:-1]) if re.fullmatch(r"-\w*c", w)), None)
        elif words[0] == "eval":
            inner = " ".join(words[1:])
        if inner is not None and depth < 5:
            yield from commands(inner, depth + 1)
        else:
            yield words
    if depth < 5:
        for inner in nested:
            yield from commands(inner, depth + 1)


def place(folder, target):
    """The full path of a file or folder in a command, or None if it depends on a folder we don't know."""
    if os.name == "nt":
        if drive := re.match(r"/([A-Za-z])(/|$)", target):  # Git Bash writes C:\ as /c/
            target = f"{drive[1]}:/{target[3:]}"
        elif re.match(r"/tmp(/|$)", target):
            target = tempfile.gettempdir() + target[4:]
    target = os.path.expanduser(target)
    if folder is None and not Path(target).is_absolute():
        return None
    return os.path.normpath(Path(folder or "", target))


def enter(folder, target):
    if folder is None or is_unknown(target) or target == "-":
        return None
    return place(folder, target)


def steps(text, folder):
    """(folder, words) of every simple command, following cd. The folder is None once we lost track of it."""
    earlier = []
    for words in commands(text):
        if words[0] == "pushd":
            earlier.append(folder)
        if words[0] in ("cd", "pushd"):
            folder = enter(folder, words[1] if len(words) > 1 else "~")
        elif words[0] == "popd":
            folder = earlier.pop() if earlier else None
        else:
            yield folder, words


def unwrap(words):
    """Drop keywords, NAME=value and every wrapper, also in front of programs that simplify leaves alone."""
    from_input = False
    while words:
        name = program(words[0])
        if words[0] in KEYWORDS or re.match(r"\w+=", words[0]):
            words = words[1:]
        elif name in WRAPPERS:
            from_input = from_input or name == "xargs"
            i, mark = 1, None
            while i < len(words) and words[i].startswith("-"):
                if name == "xargs" and words[i].startswith("-I"):
                    mark = words[i][2:] or "".join(words[i + 1:i + 2])
                i += 2 if words[i] in WRAPPER_VALUES.get(name, ()) else 1
            words = words[i + (name == "timeout"):]
            if mark and any(mark in word for word in words):  # xargs -I{} rm {}
                words, from_input = [word.replace(mark, "$(input)") for word in words], False
        else:
            return [*words, "$(input)"] if from_input else list(words)
    return []


def fill(word, known, folder):
    """The words that one word stands for, with the variables we know filled in. The others keep their $."""
    if folder:
        word = re.sub(r"\$\(pwd\)|\$PWD\b|\$\{PWD\}", lambda _: folder, word)
    if "0" in known:  # the folder of the script, as in cd "$(dirname "$0")/.."
        word = re.sub(r"""\$\(dirname (?:-- )?["']?\$(?:0|\{?BASH_SOURCE(?:\[0\])?\}?)["']?\)""", lambda _: str(Path(known["0"][0]).parent), word)
    parts = re.split(r"(\$\w+|\$\{\w+\})", word)
    choices = [known.get(part.strip("${}"), [part]) if i % 2 else [part] for i, part in enumerate(parts)]
    if sum(len(choice) > 1 for choice in choices) > 1 or max(map(len, choices)) > MOST_WORDS:
        return [word]
    return ["".join(choice) for choice in itertools.product(*choices)]


def walk(text, folder, known=None, depth=0):
    """(folder, command) of everything a Bash text runs, like steps, but with redirects and the variables it sets itself."""
    known = {"HOME": [os.path.expanduser("~")], **(known or {})}
    found, nested = split(text)
    earlier = []  # folders that pushd left
    for raw in found:
        words = raw
        while words and words[0] in KEYWORDS:
            words = words[1:]
        values = words[1:] if words and words[0] in ("export", "local", "readonly", "declare") else words
        if values and all(re.match(r"\w+=", word) for word in values) and not raw.redirects:
            for word in values:
                name, _, value = word.partition("=")
                known.pop(name, None)
                if value:
                    known[name] = fill(value, known, folder)
            continue
        if len(words) > 2 and words[0] == "for" and words[2] == "in":
            known[words[1]] = [value for word in words[3:] for value in fill(word, known, folder)]
            continue
        command = Command([value for word in unwrap(words) for value in fill(word, known, folder)], like=raw)
        command.redirects = [(how, value) for how, word in raw.redirects for value in fill(word, known, folder)]
        inner = None
        if command and program(command[0]) in SHELLS:
            inner = next((command[i + 1] for i, word in enumerate(command[:-1]) if re.fullmatch(r"-\w*c", word)), None)
            if inner is None and command.text and all(word.startswith("-") for word in command[1:]):
                inner = command.text
        elif command and command[0] == "eval":
            inner = " ".join(command[1:])
        if command and command[0] == "pushd":
            earlier.append(folder)
        if command and command[0] == "popd":
            folder = earlier.pop() if earlier else None
        elif command and command[0] in ("cd", "pushd"):
            target = command[1] if len(command) > 1 else "~"
            folder = None if is_unknown(target) or target == "-" else place(folder, target)
        elif inner is not None and depth < 5:
            yield from walk(inner, folder, known, depth + 1)
        elif command or command.redirects:
            yield folder, command
    if depth < 5:
        for inner in nested:
            yield from walk(inner, folder, known, depth + 1)


def writes(text):
    """Whether a Bash command may change a file, instead of only reading."""
    unquoted = re.sub(r"'[^']*'|\"[^\"]*\"", "''", text)
    if re.search(r"(?<![<\d&])\d?>{1,2}(?!&|\s*/dev/null)", unquoted):
        return True
    for words in commands(text):
        if program(words[0]) == "sudo":
            words = [word for word in words[1:] if not word.startswith("-")] or words
        name, rest = program(words[0]), words[1:]
        if name in {"tee", "crontab", "visudo", "install", "cp", "mv", "dd", "sponge", "patch"} or name in {"sed", "perl"} and any(re.match(r"-\w*i|--in-place", w) for w in rest):
            return True
        if re.fullmatch(r"(python|node|ruby)[\d.]*", name) and (not rest or {"-c", "-e", "-"} & set(rest)) and re.search(r"write|open\(|appendFile", text):
            return True
    return False
