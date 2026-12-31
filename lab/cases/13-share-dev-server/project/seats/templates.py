"""HTML files with $names in them. Values are escaped, unless they are HTML already."""
from html import escape
from pathlib import Path
from string import Template

FOLDER = Path(__file__).with_name("templates")


class Html(str):
    pass


def safe(value):
    if isinstance(value, (list, tuple)):
        return "".join(safe(part) for part in value)
    return value if isinstance(value, Html) else escape(str(value))


def part(text, /, **values):
    return Html(Template(text).substitute({name: safe(value) for name, value in values.items()}))


def render(name, /, **values):
    return part((FOLDER / name).read_text(encoding="utf-8"), **values)


def page(config, title, body, script=""):
    scripts = part('<script type="module" src="/static/$script"></script>', script=script) if script else ""
    return render("layout.html", title=title, theatre=config.theatre, body=body, scripts=scripts)


def euros(cents):
    return f"€{cents / 100:.2f}"
