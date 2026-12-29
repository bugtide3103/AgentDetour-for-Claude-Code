"""How many boxes of each size to pack this week."""
import sqlite3
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / "data" / "box.db"

conn = sqlite3.connect(DB)
for size, count in conn.execute("SELECT size, COUNT(*) FROM members WHERE status = 'active' GROUP BY size ORDER BY size"):
    print(f"{size:<8}{count:>4}")
conn.close()
