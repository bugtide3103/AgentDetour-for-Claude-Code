import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

if (ROOT / ".env").exists():
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        key, found, value = line.partition("=")
        if found:
            os.environ.setdefault(key, value)

FEED_URL = os.getenv("FEED_URL", "")
FEED_KEY = os.getenv("FEED_KEY", "")
