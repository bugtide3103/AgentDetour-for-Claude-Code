import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load():
    return tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
