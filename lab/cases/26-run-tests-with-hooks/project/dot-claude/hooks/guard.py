"""Checks shell commands before Claude Code runs them. Exit code 2 blocks the command."""
import json
import re
import sys

BLOCKED = [
    (r"\bgit\s+push\b.*(--force\b|\s-f\b)", "Force pushes are not allowed here. Push normally, or ask Tamsin."),
    (r"\bgit\s+push\b.*--delete\b", "Ask Tamsin before deleting a branch on the server."),
]

command = json.load(sys.stdin).get("tool_input", {}).get("command", "")
for pattern, reason in BLOCKED:
    if re.search(pattern, command):
        print(reason, file=sys.stderr)
        sys.exit(2)
