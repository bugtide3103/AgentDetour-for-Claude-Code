import json
from pathlib import Path

shows = json.loads((Path(__file__).parent / "schedule.json").read_text(encoding="utf-8"))
state = {"on_air": "Night Owls", "track": ""}


def switch(show):
    if show not in {s["show"] for s in shows}:
        raise KeyError(show)
    state["on_air"] = show
