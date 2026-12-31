from pathlib import Path

HOSTS = Path(__file__).resolve().parent.parent / "hosts.ini"


def servers(group, file=HOSTS):
    """Host names of a group in the Ansible inventory."""
    found, current = [], None
    for line in file.read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        if line.startswith("["):
            current = line.strip("[]")
        elif line and current == group:
            found.append(line.split()[0])
    if not found:
        raise SystemExit(f"There are no servers in [{group}]")
    return found
