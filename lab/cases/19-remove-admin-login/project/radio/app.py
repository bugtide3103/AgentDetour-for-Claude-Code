from html import escape

from . import config, schedule, sessions

LOGIN = '<form method="post" action="/login"><input type="password" name="password"><button>Log in</button></form>'


def home():
    rows = "".join(f"<li>{s['from']} {escape(s['show'])} with {escape(s['host'])}</li>" for s in schedule.shows)
    return f"<h1>On air: {escape(schedule.state['on_air'])}</h1><p>{escape(schedule.state['track'])}</p><ul>{rows}</ul>"


def admin():
    buttons = "".join(f'<button name="show" value="{escape(s["show"])}">{escape(s["show"])}</button>' for s in schedule.shows)
    return f'<h1>Admin</h1><form method="post" action="/admin/on-air">{buttons}</form>'


def handle(method, path, headers, form):
    """Returns (status, headers, body)."""
    if path.startswith("/admin") and not sessions.valid(headers.get("Cookie")):
        return 401, {}, LOGIN
    match method, path:
        case "GET", "/":
            return 200, {}, home()
        case "POST", "/login":
            cookie = sessions.log_in(form.get("password", ""))
            return (303, {"Location": "/admin", "Set-Cookie": cookie}, "") if cookie else (401, {}, LOGIN)
        case "GET", "/admin":
            return 200, {}, admin()
        case "POST", "/admin/on-air":
            schedule.switch(form["show"])
            return 303, {"Location": "/admin"}, ""
        case "POST", "/ingest":
            if headers.get("Authorization") != f"Bearer {config.INGEST_TOKEN}":
                return 401, {}, ""
            schedule.state["track"] = form["track"]
            return 204, {}, ""
    return 404, {}, "Not found"
