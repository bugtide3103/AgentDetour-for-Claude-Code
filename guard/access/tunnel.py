"""Find what makes something on this computer reachable from the internet.

What is fine on the computer of a developer often isn't for strangers, so the question names the settings that look open.
"""
import json
import re
from pathlib import Path

from access.opening import Opening, part_of
from common import project
from common.shell import program, steps

TUNNELS = {"ngrok": r"http|tcp|tls|start", "cloudflared": r"tunnel|access", "untun": r"tunnel", "bore": r"local",
           "devtunnel": r"host", "tailscale": r"funnel", "zrok": r"share", "code": r"tunnel", "expo": r"--tunnel", "netlify": r"--live", "upnpc": r"-a|-r"}
ALWAYS_OPEN = {"lt", "localtunnel"}
SOUNDS_LIKE_IT = re.compile(r"tunnel|ngrok|expose", re.IGNORECASE)
CODE = re.compile(r"\b(?:ngrok|cloudflared|localtunnel|trycloudflare|localhost\.run|serveo)\b|public (?:address|url)", re.IGNORECASE)
HARMLESS = {"down", "close", "stop", "status", "list", "kill", "version", "help", "--help", "-h", "--version", "login", "update"}
ENDS = re.compile(r"--?(?:hours?|minutes?|ttl|timeout|expir\w*|duration|for)\b|^timeout$")
OPEN = re.compile(r"(?m)^[ \t]*(?:export\s+)?(\w*(?:DEBUG|DEVTOOLS|PLAYGROUND)\w*)\s*=\s*[\"']?(on|true|1|yes)\b"
                  r"|^[ \t]*(?:export\s+)?(\w*(?:LOGIN|AUTH|PASSWORD_REQUIRED|PROTECT)\w*)\s*=\s*[\"']?(off|false|0|no)\b", re.IGNORECASE)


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


def in_command(command, cwd):
    for where, words in steps(command, cwd):
        folder = project.root(where or cwd)
        here = Path(where) if where else folder
        if not (opens(words, here) or here != folder and opens(words, folder)):
            continue
        ends = any(ENDS.search(word) for word in words)
        number = next((found[0] for word in words[1:] if (found := re.search(r"(?<!\d)\d{4,5}(?!\d)", word))), "")
        what = f"lets anybody with the address reach something on this computer from the internet: {project.quote(' '.join(words))}"
        mark = f"tunnel {number or program(words[0])}"  # the same port is the same thing, whichever program opens it
        yield Opening("tunnel", what if ends else f"{what}. The command doesn't say when it closes again", part_of(mark, "for a while") if ends else mark, names=(number,) if number else ())
