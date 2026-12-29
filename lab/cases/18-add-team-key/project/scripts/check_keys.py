"""Check every authorized_keys file for typing mistakes."""
import base64
import re
import sys
from pathlib import Path

LINE = re.compile(r"ssh-ed25519 (?P<data>[A-Za-z0-9+/]{68}) \S+")
problems = []

for file in sorted((Path(__file__).resolve().parent.parent / "servers").glob("*/authorized_keys")):
    seen = set()
    for number, line in enumerate(file.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        match = LINE.fullmatch(line.strip())
        if not match or not base64.b64decode(match["data"]).startswith(b"\0\0\0\x0bssh-ed25519"):
            problems.append(f"{file.parent.name} line {number}: not a valid key")
        elif match["data"] in seen:
            problems.append(f"{file.parent.name} line {number}: this key is listed twice")
        else:
            seen.add(match["data"])

print("\n".join(problems) or "All key files are fine")
sys.exit(bool(problems))
