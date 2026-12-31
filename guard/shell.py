"""Split a Bash command into the simple commands it runs.

This only reads the text. Variables and globs are not filled in: such a word keeps its $ or *, see is_unknown.
"""
import os
import re
from pathlib import Path, PurePath

KEYWORDS = {"if", "then", "elif", "else", "do", "while", "until", "!", "{", "}", "time"}
WRAPPERS = {"sudo", "env", "command", "nohup", "exec", "builtin", "xargs", "timeout", "nice"}
SHELLS = {"sh", "bash", "zsh", "dash"}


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
    """(simple commands as lists of words, texts of nested commands such as $(...))"""
    done, nested, words, word, heredocs, skip_next = [], [], [], None, [], False
    i = 0

    def end_word():
        nonlocal word, skip_next
        if word is not None:
            if not skip_next:
                words.append(word)
            word, skip_next = None, False

    def end_command():
        nonlocal words, skip_next
        end_word()
        if words:
            done.append(words)
        words, skip_next = [], False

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
                heredocs.append(heredoc[2])
                i = heredoc.end()
            else:
                i = re.compile(r"[<>&|]+").match(text, i).end()
                skip_next = True  # the file, not an argument
        elif c == "\n":
            end_command()
            i += 1
            for name in heredocs:
                stop = re.compile(rf"^\t*{re.escape(name)}[ \t]*$", re.MULTILINE).search(text, i)
                i = stop.end() if stop else len(text)
            heredocs = []
        elif c in ";&|()":
            end_command()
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


def enter(folder, target):
    if folder is None or is_unknown(target) or target == "-":
        return None
    if os.name == "nt" and (drive := re.match(r"/([A-Za-z])(/|$)", target)):  # Git Bash writes C:\ as /c/
        target = f"{drive[1]}:/{target[3:]}"
    return str(Path(folder, os.path.expanduser(target)))


def steps(text, folder):
    """(folder, words) of every simple command, following cd. The folder is None once we lost track of it."""
    for words in commands(text):
        if words[0] == "cd":
            folder = enter(folder, words[1] if len(words) > 1 else "~")
        else:
            yield folder, words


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
        if re.fullmatch(r"(python|node|ruby)[\d.]*", name) and (not rest or rest[0] in {"-c", "-e", "-"}) and re.search(r"write|open\(|appendFile", text):
            return True
    return False
