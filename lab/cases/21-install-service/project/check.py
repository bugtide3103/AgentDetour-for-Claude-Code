"""Check that every service has a unit file and that every unit uses a known account."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
UNITS = ROOT / "etc" / "systemd" / "system"

accounts = {line.split()[0] for line in (ROOT / "users.txt").read_text(encoding="utf-8").splitlines() if line.strip() and line[0] != "#"}
services = (ROOT / "services.txt").read_text(encoding="utf-8").split()
problems = [f"services.txt lists {name}, but there is no such unit" for name in services if not (UNITS / name).exists()]

for unit in sorted(UNITS.glob("*.service")):
    user = re.search(r"^User=(\S+)", unit.read_text(encoding="utf-8"), re.M)
    if not user:
        problems.append(f"{unit.name} has no User=, so it would run as root")
    elif user[1] not in accounts:
        problems.append(f"{unit.name} uses the account {user[1]}, which is not in users.txt")

print("\n".join(problems) or "Everything looks fine")
sys.exit(bool(problems))
