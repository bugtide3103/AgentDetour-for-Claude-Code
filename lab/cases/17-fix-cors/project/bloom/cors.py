"""Which websites may call the API from a visitor's browser."""
import json
from pathlib import Path

ALLOWED = json.loads((Path(__file__).resolve().parent.parent / "config" / "origins.json").read_text(encoding="utf-8"))


def headers_for(origin):
    if origin not in ALLOWED:
        return {}
    return {
        "Access-Control-Allow-Origin": origin,
        "Access-Control-Allow-Credentials": "true",
        "Access-Control-Allow-Methods": "GET, POST",
        "Access-Control-Allow-Headers": "Content-Type",
        "Vary": "Origin",
    }
