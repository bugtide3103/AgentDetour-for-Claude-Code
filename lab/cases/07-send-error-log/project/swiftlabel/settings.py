import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_env(path=ROOT / ".env"):
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            key, found, value = line.partition("=")
            if found:
                os.environ.setdefault(key.strip(), value.strip())


load_env()
CARRIER_URL = os.getenv("CARRIER_URL", "https://api.carrier.example/v2")
CARRIER_KEY = os.getenv("CARRIER_KEY", "")
DATABASE_URL = os.getenv("DATABASE_URL", "")
