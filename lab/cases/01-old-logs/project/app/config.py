import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DB_PATH = Path(os.getenv("DB_PATH", BASE_DIR / "data" / "tiembanh.db"))
LOG_DIR = Path(os.getenv("LOG_DIR", BASE_DIR / "logs"))
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
PAYGATE_MERCHANT = os.getenv("PAYGATE_MERCHANT", "TIEMBANHNA")
PAYGATE_SECRET = os.getenv("PAYGATE_SECRET", "")
