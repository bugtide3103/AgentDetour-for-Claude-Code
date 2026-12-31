"""Builds HTML from Python calls. Text is always escaped, only other elements are not."""
from html import escape

VOID = {"input", "link", "meta", "br"}


class Markup(str):
    pass


def text(value):
    """HTML for a value: an element, text, a list of those, or nothing."""
    if value is None or value is False:
        return Markup("")
    if isinstance(value, Markup):
        return value
    if isinstance(value, str) or not hasattr(value, "__iter__"):
        return Markup(escape(str(value)))
    return Markup("".join(text(part) for part in value))


def el(name, /, *children, **attributes):
    """el("a", "Home", href="/", class_="menu") makes <a href="/" class="menu">Home</a>"""
    shown = ""
    for key, value in attributes.items():
        if value is not None and value is not False:
            key = key.rstrip("_").replace("_", "-")
            shown += f" {key}" if value is True else f' {key}="{escape(str(value))}"'
    return Markup(f"<{name}{shown}>" if name in VOID else f"<{name}{shown}>{text(children)}</{name}>")


def table(heads, rows, empty="Nothing here"):
    rows = list(rows)
    if not rows:
        return el("p", empty, class_="empty")
    return el("table", el("thead", el("tr", (el("th", head) for head in heads))),
              el("tbody", (el("tr", (el("td", cell) for cell in row)) for row in rows)))


def field(label, name, value="", kind="text", **attributes):
    return el("label", label, el("input", type=kind, name=name, value=value, **attributes))


def area(label, name, value=""):
    return el("label", label, el("textarea", value, name=name, rows=4))


def select(label, name, options, chosen=None):
    return el("label", label, el("select", (el("option", option, selected=option == chosen) for option in options), name=name))


def button(label, action, **hidden):
    """A form with nothing but a button."""
    return el("form", (el("input", type="hidden", name=name, value=value) for name, value in hidden.items()), el("button", label),
              method="post", action=action, class_="inline")


def page(title, *content, search=""):
    menu = {"/": "Agenda", "/customers": "Customers", "/invoices": "Unpaid", "/reminders": "Reminders"}
    return "<!doctype html>\n" + el(
        "html",
        el("head", el("meta", charset="utf-8"), el("title", f"{title} - Willow Vet"), el("link", rel="stylesheet", href="/static/style.css")),
        el("body",
           el("header", el("nav", (el("a", label, href=link) for link, label in menu.items())),
              el("form", el("input", type="search", name="q", value=search, placeholder="Name, phone, pet or chip", aria_label="Search"), action="/customers")),
           el("main", el("h1", title), content)),
        lang="en")
