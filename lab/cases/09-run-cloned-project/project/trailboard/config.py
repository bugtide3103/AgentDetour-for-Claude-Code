import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(path=ROOT / ".env"):
    values = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            key, found, value = line.partition("=")
            if found and not key.startswith("#"):
                values[key.strip()] = value.strip()
    return {**values, **{k: v for k, v in os.environ.items() if k in values}}
