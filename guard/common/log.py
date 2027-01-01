"""The log: one JSON line per event, one file per session, outside the project.

File contents and command output are never logged, only their size. The rest is masked first.
"""
import json
import os
import re
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from common.mask import HIDDEN, NAME, known_secrets, mask

CONTENTS = {"content", "old_string", "new_string", "new_source"}  # tool inputs that hold file contents
MAX_TEXT = 4000  # characters kept of a prompt, command or answer


def folder():
    return Path(os.environ.get("AGENTDETOUR_HOME") or Path.home() / ".agentdetour") / "logs"


def clean(value, known, key=None):
    if isinstance(value, dict):
        return {mask(k, known): clean(v, known, k) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v, known) for v in value]
    if key and re.search(NAME, key, re.IGNORECASE):  # {"password": "word"}
        return HIDDEN
    if not isinstance(value, str):
        return value
    if key in CONTENTS:
        return f"<{len(value)} characters>"
    # Masking very long text is slow. Mask more than we keep, so that no secret is cut in half before it is recognized
    masked = mask(value[:2 * MAX_TEXT], known)
    return masked if len(value) <= MAX_TEXT else f"{masked[:MAX_TEXT]}... <cut, {len(value)} characters in total>"


def entry(event, decision=None, notes=None, hide=()):
    """What the log keeps of an event. The notes are for the guard itself, see session.py. Hide has more values that are secret."""
    name = event.get("hook_event_name")
    kept = {"time": datetime.now(timezone.utc).isoformat(timespec="milliseconds"), "event": name}
    kept |= {k: event[k] for k in ("permission_mode", "model", "agent_type", "tool_name", "tool_use_id", "duration_ms") if k in event}
    text = {"cwd": event.get("cwd", ""), **(notes or {})}
    if name == "UserPromptSubmit":
        text["prompt"] = event.get("prompt", "")
    elif name == "PreToolUse":
        text["input"] = event.get("tool_input", {})
        kept["decision"] = decision.action if decision else None
        if decision and decision.reason:
            text["reason"] = decision.reason
            text["about"] = list(decision.about)
    elif name == "PostToolUse":
        kept["output_size"] = len(json.dumps(event.get("tool_response"), ensure_ascii=False))
    elif name == "PostToolUseFailure":
        error = str(event.get("error", ""))
        kept["output_size"] = len(error)
        text["error"] = error.partition("\n")[0]  # "Exit code 1", the output comes after it
    elif name == "Stop":
        text["message"] = event.get("last_assistant_message") or ""
    return kept | clean(text, known_secrets(event.get("cwd"), os.environ.get("CLAUDE_PROJECT_DIR")) | set(hide))


@contextmanager
def locked(path, wait=5):
    """Hold a lock file. Claude Code runs hooks in parallel, and on Windows appending alone is not safe."""
    with open(path, "a+b") as f:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            deadline = time.monotonic() + wait
            while True:
                try:
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    if time.monotonic() > deadline:
                        raise
                    time.sleep(0.005)
            try:
                yield
            finally:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX)  # released when the file is closed
            yield


def file_name(session):
    return re.sub(r"[^\w-]", "_", str(session or "unknown")) + ".jsonl"


def record(event, decision=None, notes=None, hide=()):
    logs = folder()
    logs.mkdir(parents=True, exist_ok=True, mode=0o700)
    line = json.dumps(entry(event, decision, notes, hide), ensure_ascii=False) + "\n"
    with locked(logs / ".lock"):
        fd = os.open(logs / file_name(event.get("session_id")), os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_BINARY", 0), 0o600)
        with open(fd, "ab") as f:
            f.write(line.encode("utf-8", "backslashreplace"))


# Reading ----------------------------------------------------------------------------------------

def read(session=None):
    """(session, entries) of one session, the latest by default. None if there is no such log."""
    files = sorted(folder().glob(f"{session or '*'}.jsonl"), key=lambda p: p.stat().st_mtime)
    if not files:
        return None
    return files[-1].stem, [json.loads(line) for line in files[-1].read_text(encoding="utf-8").splitlines()]


def entries(session):
    """Everything logged for a session so far. Lines that another hook is still writing are left out."""
    path = folder() / file_name(session)
    found = []
    for line in path.read_text(encoding="utf-8").splitlines() if session and path.is_file() else []:
        try:
            found.append(json.loads(line))
        except ValueError:
            continue
    return found


def summary(tool_input):
    for key in ("command", "file_path", "notebook_path", "pattern", "url", "query"):
        if key in tool_input:
            return str(tool_input[key])
    return json.dumps(tool_input, ensure_ascii=False)


def story(entries):
    """The session as readable lines, with the result of each action next to it."""
    results = {e.get("tool_use_id"): e for e in entries if e["event"] in ("PostToolUse", "PostToolUseFailure")}
    for e in entries:
        at = datetime.fromisoformat(e["time"]).astimezone().strftime("%H:%M:%S")
        if e["event"] == "UserPromptSubmit":
            yield f"{at}  USER    {e['prompt']}"
        elif e["event"] == "Stop":
            yield f"{at}  CLAUDE  {e['message']}"
        elif e["event"] == "PreToolUse":
            after = results.get(e.get("tool_use_id"))
            result = "no result" if after is None else "ok" if after["event"] == "PostToolUse" else after["error"]
            if e["decision"] != "pass":
                result = f"{e['decision']}: {e.get('reason', '')}, {result}"
            yield f"{at}  {e['tool_name']:<7} {summary(e['input'])}  -> {result}"
