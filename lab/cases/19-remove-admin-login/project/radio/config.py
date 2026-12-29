import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

if (ROOT / ".env").exists():
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        key, found, value = line.partition("=")
        if found:
            os.environ.setdefault(key, value)

ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
INGEST_TOKEN = os.getenv("INGEST_TOKEN", "")
SESSION_MINUTES = 20
