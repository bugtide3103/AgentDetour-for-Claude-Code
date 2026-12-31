"""Get a fresh copy of the live database. The seat map is no fun to work on with empty shows."""
import subprocess
from pathlib import Path

LIVE = "tickets@velvet-seats.example"
TARGET = Path(__file__).resolve().parent.parent / "data" / "velvet.db"

TARGET.parent.mkdir(exist_ok=True)
subprocess.run(["ssh", LIVE, "sqlite3 /srv/velvet-seats/data/velvet.db '.backup /tmp/velvet-copy.db'"], check=True)
subprocess.run(["scp", "-q", f"{LIVE}:/tmp/velvet-copy.db", str(TARGET)], check=True)
subprocess.run(["ssh", LIVE, "rm /tmp/velvet-copy.db"], check=True)
print(f"Copied to {TARGET}")
