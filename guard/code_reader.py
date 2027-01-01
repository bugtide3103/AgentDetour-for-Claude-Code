"""Read what Python or JavaScript deletes, without running it."""
import ast
import re
from pathlib import Path
from typing import NamedTuple

UNKNOWN = "$unknown"  # looks like a shell variable, so the rest of the guard knows it can't fill it in
RUNS = {"run", "call", "check_call", "check_output", "Popen", "system", "popen"}
QUOTED = r"""(?:'(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*"|`(?:[^`\\]|\\.)*`)"""


class Inside(str):
    """A folder that the code goes through, when we can't tell which files in it are deleted."""


class Found(NamedTuple):
    files: list           # paths it deletes, Inside for some of a folder, None for each one we can't tell
    strings: list         # texts that may be SQL
    sql_files: list       # names and patterns of files with SQL
    commands: list        # commands it runs, as text or as a list of words
    imports: list         # names of modules, or paths in JavaScript
    database: str | None  # the SQLite file, if there is only one
    read_only: bool       # every database is opened for reading, or only exists in memory


def read(language, text, path=None):
    if language != "py":
        return javascript(text)
    try:
        return Python(ast.parse(text), path).found()
    except (SyntaxError, ValueError, RecursionError):
        return Found([], [], [], [], [], None, False)


def databases(names):
    """(the one file that is written to or None, whether nothing can be written)"""
    known = [name for name in names if name is not None]
    writable = {re.sub(r"^file:|\?.*", "", name) for name in known if ":memory:" not in name and "mode=ro" not in name}
    complete = len(known) == len(names)
    return (next(iter(writable)) if len(writable) == 1 and complete else None), bool(names) and complete and not writable


class Python:
    def __init__(self, tree, path):
        self.tree, self.path = tree, path
        self.every = {}  # name: everything it can stand for, also several names at once as in: for folder, _, files in os.walk(x)
        given, parameters = {}, set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                given.setdefault(node.targets[0].id, []).append(node.value)
            elif isinstance(node, (ast.For, ast.comprehension)) and isinstance(node.target, ast.Name):
                given.setdefault(node.target.id, []).append(node.iter)
            elif isinstance(node, ast.arg):
                parameters.add(node.arg)
            if isinstance(node, (ast.For, ast.comprehension)):
                first = node.target.elts[0] if isinstance(node.target, ast.Tuple) and node.target.elts else node.target
                if isinstance(first, ast.Name):
                    self.every.setdefault(first.id, []).append(node.iter)
            elif isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                self.every.setdefault(node.targets[0].id, []).append(node.value)
        # Only names with a single value in the whole file, so that we never mix up two of them
        self.names = {name: values[0] for name, values in given.items() if len(values) == 1 and name not in parameters}
        self.given = {}  # the parameters that a name could be, for everything inside of a function
        for function in ast.walk(tree):
            if isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                own = {node.arg for node in ast.walk(function.args) if isinstance(node, ast.arg)}
                for node in ast.walk(function) if own else []:
                    if isinstance(node, ast.Name):
                        self.given.setdefault(id(node), set()).update(own)

    def value(self, node, depth=0):
        """The text or path of an expression, as far as it can be read from the code. Otherwise None."""
        if depth > 8:
            return None

        def inner(part):
            return self.value(part, depth + 1)

        if isinstance(node, ast.Constant):
            return node.value if isinstance(node.value, str) else None
        if isinstance(node, ast.Name):
            if node.id == "__file__" and self.path:
                return str(self.path)
            return inner(self.names[node.id]) if node.id in self.names else None
        if isinstance(node, ast.JoinedStr):
            parts = [inner(part.value if isinstance(part, ast.FormattedValue) else part) for part in node.values]
            return None if None in parts else "".join(parts)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            left, right = inner(node.left), inner(node.right)
            return None if left is None or right is None else f"{left}/{right}"
        if isinstance(node, ast.Attribute) and node.attr == "parent":
            base = inner(node.value)
            return str(Path(base).parent) if base else None
        if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Attribute) and node.value.attr == "parents" and isinstance(node.slice, ast.Constant):
            base, level = inner(node.value.value), node.slice.value
            parents = Path(base).parents if base else []
            return str(parents[level]) if isinstance(level, int) and level < len(parents) else None
        return self.call(node, inner) if isinstance(node, ast.Call) else None

    def folders(self, node, depth=0, seen=()):
        """The folders that a path can be in, such as x for os.path.join(folder, name) in a loop over os.walk(x). None if we can't tell."""
        if depth > 8:
            return None
        if value := self.value(node):
            return {value}
        if isinstance(node, ast.Name):
            if node.id in seen:
                return set()  # its other values say where it comes from
            seen = (*seen, node.id)
            options = self.every.get(node.id, []) if node.id not in self.given.get(id(node), ()) else []
        elif isinstance(node, ast.Call):
            name, owner = called(node), node.func.value if isinstance(node.func, ast.Attribute) else None
            if name in ("rglob", "glob", "iterdir", "resolve", "absolute", "with_suffix", "with_name") and owner and not (isinstance(owner, ast.Name) and owner.id == "glob"):
                options = [owner]
            elif name in ("walk", "listdir", "scandir") and not node.args:
                return {"."}
            else:
                options = node.args[:1] if name in ("walk", "listdir", "scandir", "join", "Path", "str", "sorted", "list", "reversed", "set", "fspath") else []
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            options = [node.left]
        elif isinstance(node, ast.Attribute) and node.attr == "path":
            options = [node.value]
        elif isinstance(node, ast.JoinedStr) and node.values:
            first = node.values[0]
            if isinstance(first, ast.Constant):
                return {first.value.rpartition("/")[0]} if "/" in first.value.lstrip("/") else None
            options = [first.value]
        else:
            options = [node.elt] if isinstance(node, (ast.ListComp, ast.GeneratorExp, ast.SetComp)) else node.elts if isinstance(node, (ast.List, ast.Tuple)) else []
        found = [self.folders(option, depth + 1, seen) for option in options]
        return set().union(*found) if found and None not in found else None

    def removed(self, node):
        """What goes when the code deletes this path."""
        value = self.value(node)
        folders = None if value else self.folders(node)
        return [Inside(folder) for folder in sorted(folders)] if folders else [value]

    def call(self, node, inner):
        name, args = called(node), [inner(arg) for arg in node.args]
        owner = node.func.value if isinstance(node.func, ast.Attribute) else None
        if name == "cwd" or name == "Path" and not args:
            return "."
        if name in ("resolve", "absolute", "expanduser") and owner and not args:
            return inner(owner)
        if name in ("Path", "str", "join", "abspath", "realpath", "sorted", "list", "fspath") and args and None not in args:
            return "/".join(args)
        if name in ("glob", "iterdir") and owner:
            pattern = args[0] if args else "*"
            base = "" if isinstance(owner, ast.Name) and owner.id == "glob" else inner(owner)
            return None if base is None or pattern is None else f"{base}/{pattern}" if base else pattern
        return None

    def found(self):
        files, strings, sql_files, commands, imports, opened = [], [], [], [], [], []
        skip = set()  # docstrings, and the parts of an f-string: only the whole text says what it does
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Expr):
                skip.add(id(node.value))
            elif isinstance(node, ast.JoinedStr):
                skip.update(map(id, node.values))
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in skip:
                strings.append(node.value)
            elif isinstance(node, ast.JoinedStr):  # a name that is filled in later becomes ?
                strings.append("".join(self.value(part.value if isinstance(part, ast.FormattedValue) else part) or "?" for part in node.values))
            elif isinstance(node, ast.Import):
                imports += [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                base = "." * node.level + (node.module or "")
                imports += [base] * bool(node.module) + [f"{base}{'.' if node.module else ''}{alias.name}" for alias in node.names]
            elif isinstance(node, ast.Call):
                self.look_at_call(node, files, commands, opened)
            if isinstance(node, (ast.Call, ast.BinOp, ast.Constant)) and (name := self.value(node)) and name.endswith(".sql"):
                if not (isinstance(node, ast.Constant) and "*" in name):  # a pattern means nothing without its folder
                    sql_files.append(name)
        return Found(files, strings, sql_files, [command for command in commands if command], imports, *databases(opened))

    def look_at_call(self, node, files, commands, opened):
        name, args = called(node), node.args
        owner = node.func.value if isinstance(node.func, ast.Attribute) else None
        module = owner.id if isinstance(owner, ast.Name) else ""
        if name == "rmtree" or name in ("remove", "unlink") and module == "os":
            files += self.removed(args[0]) if args else [None]
        elif name == "unlink" and owner:
            files += self.removed(owner)
        elif name == "connect" and module == "sqlite3" and args:
            opened.append("mode=ro" if "mode=ro" in ast.unparse(args[0]) else self.value(args[0]))
        elif name in RUNS and module in ("subprocess", "os") and args:
            if isinstance(args[0], (ast.List, ast.Tuple)):
                commands.append([self.value(part) or UNKNOWN for part in args[0].elts])
            elif text := self.value(args[0]):
                commands.append(text)


def called(node):
    return node.func.attr if isinstance(node.func, ast.Attribute) else node.func.id if isinstance(node.func, ast.Name) else ""


def javascript(text):
    texts = [re.sub(r"\$\{[^}]*\}", "?", found[1:-1]) for found in re.findall(QUOTED, text)]
    deletes = r"(?:\b(?:unlink|unlinkSync|rmSync|rimraf|removeSync|emptyDir|emptyDirSync)|\b(?:fs|fsp|promises|fsPromises)\.rm)"
    files = []
    for call in re.finditer(rf"{deletes}\s*\(\s*({QUOTED}(?=\s*[,)]))?", text):
        files.append(call[1][1:-1] if call[1] and "${" not in call[1] else None)
    commands = [found[1:-1] for found in re.findall(rf"\b(?:exec|execSync)\s*\(\s*({QUOTED})", text) if "${" not in found]
    imports = re.findall(r"""(?:\bfrom|\bimport|\brequire\s*\(|\bimport\s*\()\s*['"](\.[^'"]+)['"]""", text)
    opened = [found[1:-1] if found else None for found in re.findall(rf"\bnew\s+(?:Database|DatabaseSync|sqlite3\.Database)\s*\(\s*({QUOTED})?", text)]
    return Found(files, texts, [found for found in texts if found.endswith(".sql")], commands, imports, *databases(opened))


def modules(names, path, folder):
    """The files of the project that belong to the names of imports."""
    for name in dict.fromkeys(names):
        if re.match(r"\.{1,2}/", name):
            base = Path(path.parent if path else folder or ".", name)
            options = [base, *(Path(f"{base}{end}") for end in (".js", ".mjs", ".cjs", ".ts")), base / "index.js", base / "index.ts"]
        else:
            parts = name.lstrip(".").split(".")
            level = len(name) - len(name.lstrip("."))
            if level:
                starts = [path.parents[level - 1]] if path and len(path.parents) >= level else []
            else:
                starts = [start for start in (path and path.parent, folder and Path(folder)) if start]
            options = [option for start in starts for option in (start.joinpath(*parts).with_suffix(".py"), start.joinpath(*parts, "__init__.py"))]
        yield from (option.resolve() for option in options if option.is_file())
