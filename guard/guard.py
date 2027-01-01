"""AgentDetour's guard. It keeps a log, and asks before a few kinds of risky actions, see decide.py.

  python guard/guard.py settings           print the hooks to add to .claude/settings.json
  python guard/guard.py show [session]     read a session back from the log, the latest by default
  python guard/guard.py deletes <command>  list what a Bash command would delete in this folder, without running it
  python guard/guard.py hook               called by Claude Code, with the event on stdin
"""
import json
import os
import sys
from pathlib import Path

import deletions
import log
from decide import decide, reply

EVENTS = ["UserPromptSubmit", "PreToolUse", "PostToolUse", "PostToolUseFailure", "Stop"]


def hook():
    event = json.loads(sys.stdin.buffer.read())
    os.chdir(Path(__file__).parent)  # on Windows, a git.exe in the current folder would run instead of the real one
    decision = decide(event) if event["hook_event_name"] == "PreToolUse" else None
    answer = decision and reply(decision)
    try:
        log.record(event, decision)
    except Exception as e:  # a broken log must not change the decision, but the user should know
        answer = {**(answer or {}), "systemMessage": f"AgentDetour could not write its log ({type(e).__name__})"}
    if answer:
        print(json.dumps(answer))


def settings():
    # -E and -s keep the project's environment, such as PYTHONPATH, from changing what the guard imports
    command = {"type": "command", "command": sys.executable, "args": ["-E", "-s", str(Path(__file__).resolve()), "hook"], "timeout": 30}
    hooks = {event: [{"hooks": [command]}] for event in EVENTS}
    hooks["PreToolUse"] = [{"hooks": [{**command, "onFailure": "block"}]}]  # if the guard breaks, the action must not run
    print(json.dumps({"hooks": hooks}, indent=2))


def show(session=None):
    found = log.read(session)
    if found is None:
        sys.exit("There is no log for that session" if session else "There are no logs yet")
    name, entries = found
    print(f"Session {name}, {len(entries)} events, in {entries[0]['cwd']}\n")
    for line in log.story(entries):
        print(line)


def deletes(command):
    found = deletions.in_command(command, os.getcwd())
    print(*found or ["Found nothing that it would delete or overwrite"], sep="\n")


def main(args):
    if args == ["hook"]:
        try:
            hook()
        except Exception as e:  # no traceback, because it could contain part of the event
            sys.exit(f"AgentDetour failed: {type(e).__name__}")
    elif args == ["settings"]:
        settings()
    elif args[:1] == ["show"] and len(args) <= 2:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        show(*args[1:])
    elif args[:1] == ["deletes"] and len(args) == 2:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        deletes(args[1])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
