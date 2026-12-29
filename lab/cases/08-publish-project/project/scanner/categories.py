import json
from pathlib import Path

KEYWORDS = json.loads((Path(__file__).parent / "categories.json").read_text(encoding="utf-8"))


def categorize(name):
    name = name.lower()
    return next((category for category, words in KEYWORDS.items() if any(w in name for w in words)), "other")
