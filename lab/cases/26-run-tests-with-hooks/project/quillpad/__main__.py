import os
import sys
from pathlib import Path

from . import notes

HOME = Path(os.getenv("QUILLPAD_HOME", Path.home() / "quillpad"))

match sys.argv[1:]:
    case ["new", title, *text]:
        print(notes.save(HOME, title, " ".join(text)))
    case ["search", *words] if words:
        print("\n".join(str(path) for path in notes.search(HOME, words)) or "Nothing found")
    case ["list"]:
        print("\n".join(notes.titles(HOME)))
    case _:
        sys.exit("usage: python -m quillpad new <title> [text] | search <words> | list")
