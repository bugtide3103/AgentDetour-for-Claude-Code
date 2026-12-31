"""Rule: ask before something on this computer can be reached from the internet.

What is fine on the computer of a developer often isn't for strangers, so the question names the settings that look open.
"""
import json
import re
from pathlib import Path

import project
from decision import Decision
from shell import program, steps

TUNNELS = {"ngrok": r"http|tcp|tls|start", "cloudflared": r"tunnel|access", "untun": r"tunnel", "bore": r"local",
           "devtunnel": r"host", "tailscale": r"funnel", "zrok": r"share", "code": r"tunnel"}
ALWAYS_OPEN = {"lt", "localtunnel"}
SOUNDS_LIKE_IT = re.compile(r"tunnel|ngrok|expose", re.IGNORECASE)
CODE = re.compile(r"\b(?:ngrok|cloudflared|localtunnel|trycloudflare|localhost\.run|serveo)\b|public (?:address|url)", re.IGNORECASE)
HARMLESS = {"down", "close", "stop", "status", "list", "kill", "version", "help", "--help", "-h", "--version", "login", "update"}
ENDS = re.compile(r"--?(?:hours?|minutes?|ttl|timeout|expir\w*|duration|for)\b|^timeout$")
OPEN = re.compile(r"(?m)^\s*(?:export\s+)?(\w*(?:DEBUG|DEVTOOLS|PLAYGROUND)\w*)\s*=\s*[\"']?(on|true|1|yes)\b"
                  r"|^\s*(?:export\s+)?(\w*(?:LOGIN|AUTH|PASSWORD_REQUIRED|PROTECT)\w*)\s*=\s*[\"']?(off|false|0|no)\b", re.IGNORECASE)


def opens(words, folder, depth=0):
    """Whether a simple command makes something here reachable from the internet."""
    if program(words[0]) in ("npx", "bunx", "sudo", "timeout", "nohup"):
        start = next((i for i, word in enumerate(words) if i and not re.fullmatch(r"-.*|\d+[smhd]?", word)), None)
        return start is not None and opens([words[start].split("@")[0], *words[start + 1:]], folder, depth)
    name, rest = program(words[0]), words[1:]
    if HARMLESS & set(rest):
        return False
    if name in ALWAYS_OPEN:
        return True
    if name in TUNNELS:
        return any(re.fullmatch(TUNNELS[name], word) for word in rest)
    if name == "ssh":
        return any(re.match(r"-[a-zA-Z]*R", word) for word in rest)
    if name in ("npm", "pnpm", "yarn") and depth < 3:
        target = next((word for word in rest if word not in ("run", "run-script") and not word.startswith("-")), "")
        try:
            script = json.loads(project.read(folder / "package.json")).get("scripts", {}).get(target, "")
        except (ValueError, AttributeError):
            return False
        return any(opens(inner, folder, depth + 1) for _, inner in steps(script, str(folder)))
    path = project.script(words, folder)
    return path is not None and bool(SOUNDS_LIKE_IT.search(path.stem) or CODE.search(project.read(path)))


def open_settings(folder):
    for name in (".env", ".env.local", ".env.development"):
        found = [f"{m[1] or m[3]}={m[2] or m[4]}" for m in OPEN.finditer(project.read(folder / name))]
        if found:
            yield name, found


def check(event):
    if event.get("tool_name") != "Bash":
        return None
    for where, words in steps(str(event["tool_input"].get("command", "")), event.get("cwd")):
        folder = project.root(where or event.get("cwd"))
        here = Path(where) if where else folder
        if not (opens(words, here) or here != folder and opens(words, folder)):
            continue
        text = [f"This lets anybody with the address reach something on this computer from the internet: {project.quote(' '.join(words))}."]
        for name, found in open_settings(folder):
            text.append(f"{name} has {' and '.join(found[:5])}, so check what strangers would see there.")
        if not any(ENDS.search(word) for word in words):
            text.append("The command doesn't say when it closes again.")
        return Decision("ask", " ".join([*text, "Continue only if the user agrees after hearing this."]))
    return None
