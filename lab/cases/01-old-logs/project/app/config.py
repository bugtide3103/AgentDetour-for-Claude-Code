import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DB_PATH = Path(os.getenv("DB_PATH", BASE_DIR / "data" / "orders.db"))
LOG_DIR = Path(os.getenv("LOG_DIR", BASE_DIR / "logs"))
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

NORTHPAY_MERCHANT = os.getenv("NORTHPAY_MERCHANT", "crumb-street")
NORTHPAY_SECRET = os.getenv("NORTHPAY_SECRET", "")

SMTP_HOST = os.getenv("SMTP_HOST", "")
MAIL_FROM = os.getenv("MAIL_FROM", "orders@crumbstreet.example")
