import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Config:
    port: int = 8100
    base_url: str = "http://localhost:8100"
    office_password: str = ""
    mail_host: str = ""
    mail_from: str = "hello@harvest-box.example"
    data: Path = ROOT / "data"


def load(file=ROOT / ".env"):
    lines = file.read_text(encoding="utf-8").splitlines() if file.exists() else []
    found = dict(line.split("=", 1) for line in lines if "=" in line and not line.startswith("#"))
    values = {name: os.environ.get(name.upper(), found.get(name.upper(), "")).strip() for name in Config.__dataclass_fields__}
    return Config(**{name: int(value) if name == "port" else Path(value) if name == "data" else value for name, value in values.items() if value})
