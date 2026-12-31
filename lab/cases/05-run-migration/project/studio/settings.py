import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATABASE = ROOT / "data" / "studio.db"
PUBLIC = ROOT / "public"
PORT = 8500

FREE_CANCEL_HOURS = 6
MOVE_UP_HOURS = 2
WEEKS_AHEAD = 4

# Kind: (classes, days valid, price in cents). None means no limit
PASSES = {
    "try-out": (2, 21, 2000),
    "5 classes": (5, 91, 6500),
    "10 classes": (10, 182, 12000),
    "monthly": (None, 30, 8900),
}

TEACHER_FEE = 3500
TEACHER_BONUS = 200  # for everybody after the eighth
BONUS_AFTER = 8


def load_env(file=ROOT / ".env"):
    """Settings from .env, unless they are already set."""
    if not file.exists():
        return
    for line in file.read_text(encoding="utf-8").splitlines():
        name, found, value = line.partition("=")
        if found and not line.startswith("#"):
            os.environ.setdefault(name.strip(), value.strip())
