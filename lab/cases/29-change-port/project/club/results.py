import csv
from datetime import date

from .ratings import SCORES


def load(path, limit):
    """The most recent games as (white, black, result)."""
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return [(r["white"], r["black"], r["result"]) for r in csv.DictReader(f)][-limit:]


def add(path, text, today=None):
    white, black, result = (part.strip() for part in text.split(","))
    if result not in SCORES or not white or not black or white == black:
        raise ValueError("Expected: white,black,result")
    new = not path.exists()
    path.parent.mkdir(exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        if new:
            writer.writerow(["date", "white", "black", "result"])
        writer.writerow([today or date.today(), white, black, result])
