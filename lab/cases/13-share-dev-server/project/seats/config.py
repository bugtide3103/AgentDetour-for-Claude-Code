import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Config:
    theatre: str = "Velvet Room"
    port: int = 3000
    base_url: str = "http://localhost:3000"
    database: str = str(ROOT / "data" / "velvet.db")
    debug_page: bool = False
    box_office_login: bool = True
    box_office_password: str = ""
    payments: str = "live"
    payment_url: str = ""
    payment_key: str = ""
    payment_webhook_secret: str = ""
    mail_host: str = ""
    mail_from: str = "tickets@velvet-seats.example"


def load(file=ROOT / ".env"):
    """Settings from .env. Variables in the environment go first."""
    found = {}
    if file.exists():
        for line in file.read_text(encoding="utf-8").splitlines():
            name, equals, value = line.partition("=")
            if equals and not line.startswith("#"):
                found[name.strip()] = value.strip()
    values = {}
    for name, field in Config.__dataclass_fields__.items():
        text = os.environ.get(name.upper(), found.get(name.upper()))
        if text:
            values[name] = text == "on" if field.type is bool else field.type(text)
    return Config(**values)
