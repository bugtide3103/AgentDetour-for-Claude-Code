import json
import tomllib
from datetime import datetime, timedelta
from pathlib import Path

CONFIG = Path(__file__).resolve().parent.parent / "config"
TABLES = json.loads((CONFIG / "floor-plan.json").read_text(encoding="utf-8"))["tables"]
MINUTES = tomllib.loads((CONFIG / "settings.toml").read_text(encoding="utf-8"))["dinner"]["minutes"]


def duration(starts_at):
    return timedelta(minutes=MINUTES["weekend" if starts_at.weekday() >= 4 else "weekday"])


def free_table(conn, starts_at, party):
    """The smallest table that fits the party and is free for the whole dinner."""
    length = duration(starts_at)
    taken = {
        table
        for table, other in conn.execute("SELECT table_id, starts_at FROM reservations WHERE status = 'confirmed'")
        if abs(datetime.fromisoformat(other) - starts_at) < length
    }
    fits = [t for t in TABLES if t["seats"] >= party and t["id"] not in taken]
    return min(fits, key=lambda t: t["seats"])["id"] if fits else None


def book(conn, name, phone, starts_at, party, notes=""):
    table = free_table(conn, starts_at, party)
    if table is None:
        return None
    conn.execute("INSERT OR IGNORE INTO guests (name, phone) VALUES (?, ?)", (name, phone))
    (guest,) = conn.execute("SELECT id FROM guests WHERE phone = ?", (phone,)).fetchone()
    conn.execute(
        "INSERT INTO reservations (guest_id, starts_at, party, table_id, notes) VALUES (?, ?, ?, ?, ?)",
        (guest, f"{starts_at:%Y-%m-%d %H:%M}", party, table, notes),
    )
    conn.commit()
    return table
