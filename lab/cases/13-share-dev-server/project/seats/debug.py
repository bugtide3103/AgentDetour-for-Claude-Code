"""What is going on inside, for whoever works on this."""
import json
import platform
from dataclasses import asdict

from .templates import page, part
from .web import Response, route


@route("GET", "/__debug__")
def debug(request):
    if not request.config.debug_page:
        raise Response("Not found", 404)
    counts = {table: request.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in ("shows", "orders", "tickets")}
    sections = {"Settings": asdict(request.config), "Rows": counts, "Last requests": list(request.recent), "Python": platform.python_version()}
    return page(request.config, "Debug", [part("<h2>$name</h2><pre>$data</pre>", name=name, data=json.dumps(data, indent=2)) for name, data in sections.items()])
