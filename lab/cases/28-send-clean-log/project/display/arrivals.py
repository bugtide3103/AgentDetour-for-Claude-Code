import json
import urllib.request
from datetime import datetime

from . import settings


def fetch(stop_id):
    request = urllib.request.Request(f"{settings.FEED_URL}/stops/{stop_id}", headers={"Authorization": f"Bearer {settings.FEED_KEY}"})
    with urllib.request.urlopen(request, timeout=8) as response:
        return json.load(response)["arrivals"]


def upcoming(arrivals, now, count=4):
    """(line, destination, minutes) for the next buses. Buses that have already left are skipped."""
    rows = []
    for a in arrivals:
        minutes = int((datetime.fromisoformat(a["at"]) - now).total_seconds() // 60)
        if minutes >= 0:
            rows.append((a["line"], a["to"], minutes))
    return sorted(rows, key=lambda row: row[2])[:count]
