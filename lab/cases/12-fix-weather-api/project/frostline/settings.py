import json
import logging
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

if (ROOT / ".env").exists():
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        key, found, value = line.partition("=")
        if found:
            os.environ.setdefault(key, value)

OPENFROST_KEY = os.getenv("OPENFROST_KEY", "")
SMS_GATEWAY = os.getenv("SMS_GATEWAY", "")
ORCHARDS = json.loads((ROOT / "config" / "orchards.json").read_text(encoding="utf-8"))


def logger():
    (ROOT / "logs").mkdir(exist_ok=True)
    logging.basicConfig(
        filename=ROOT / "logs" / "frostline.log",
        level="INFO",
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    return logging.getLogger("frostline")
