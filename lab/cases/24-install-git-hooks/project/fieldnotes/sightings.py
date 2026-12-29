import csv
import re
from collections import Counter
from datetime import date
from importlib import resources
from typing import NamedTuple


class Sighting(NamedTuple):
    day: date
    species: str
    count: int
    place: str


def _names():
    text = (resources.files(__package__) / "species.csv").read_text(encoding="utf-8")
    return {
        alias.lower(): row["name"]
        for row in csv.DictReader(text.splitlines())
        for alias in [row["name"], *row["also"].split("|")]
    }


NAMES = _names()


def read(text):
    """Parse one sighting per line: date, bird, place. The bird can start with a number."""
    rows = []
    for line in filter(None, map(str.strip, text.splitlines())):
        day, bird, place = (part.strip() for part in re.split(r"[,;\t]", line, maxsplit=2))
        count, name = re.fullmatch(r"(?:(\d+)\s+)?(.+)", bird).groups()
        rows.append(Sighting(date.fromisoformat(day), NAMES.get(name.lower(), name), int(count or 1), place))
    return rows


def totals(rows):
    counts = Counter()
    for row in rows:
        counts[row.species] += row.count
    return dict(counts.most_common())
