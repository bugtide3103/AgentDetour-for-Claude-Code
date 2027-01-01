"""AgentDetour's guard. It keeps a log, and asks before a few kinds of risky actions, see decide.py.

  python guard/guard.py settings           print the hooks to add to .claude/settings.json
  python guard/guard.py show [session]     read a session back from the log, the latest by default
  python guard/guard.py deletes [--powershell] <command>
                                           list what a Bash or PowerShell command would delete in this folder, without running it
  python guard/guard.py sends [--powershell] <command>
                                           list what it would send away, where to, and which secrets or personal data are in it
  python guard/guard.py opens [--powershell] <command>
                                           list who would get in or get more rights because of it
  python guard/guard.py hook               called by Claude Code, with the event on stdin
"""
import json
import os
import sys
from pathlib import Path

from access import openings
from common import log, session
from data_leak import audience, sending, sensitive
from data_loss import consequences, deletions
from decide import decide, reply

EVENTS = ["UserPromptSubmit", "PreToolUse", "PostToolUse", "PostToolUseFailure", "Stop"]


def hook():
    event = json.loads(sys.stdin.buffer.read())
    os.chdir(Path(__file__).parent)  # on Windows, a git.exe in the current folder would run instead of the real one
    decision = decide(event) if event["hook_event_name"] == "PreToolUse" else None
    answer = decision and reply(decision)
    try:
        past = session.load(event)
        log.record(event, decision, session.note(event, past), session.hidden(event, past))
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


def show(name=None):
    found = log.read(name)
    if found is None:
        sys.exit("There is no log for that session" if name else "There are no logs yet")
    name, entries = found
    print(f"Session {name}, {len(entries)} events, in {entries[0]['cwd']}\n")
    for line in log.story(entries):
        print(line)


def deletes(command, tool="Bash"):
    found = deletions.in_command(command, os.getcwd(), tool)
    print(*found[:20] or ["Found nothing that it would delete or overwrite"], sep="\n")
    if len(found) > 20:
        print(f"... {len(found)} in total")
    for result in consequences.check(found, folder=os.getcwd()):
        print(f"\n{str(result)[0].upper()}{str(result)[1:]}")
        if result.state != "safe":
            print(f"  {result.safer}")


def sends(command, tool="Bash"):
    found = sending.in_command(command, os.getcwd(), tool)
    print(*found or ["Found nothing that it would send"], sep="\n")
    for one in found:
        look = sensitive.Look(os.getcwd())
        inside = look.sending(one)
        print(f"\nIn what goes to {one.to or 'an unclear place'}: {sensitive.describe(inside) or 'no secrets or personal data found'}{'. Not everything could be read' if look.partly else ''}")
        who = audience.Places(os.getcwd()).who(one, [finding.what for finding in inside])
        print(f"Who can read it: {who.who}{f', because {who.why}' if who.why else ''}")


def opens(command, tool="Bash"):
    found = openings.in_command(command, os.getcwd(), tool)
    print(*(f"This {opening.what}" for opening in found) if found else ["Found nothing that it would open"], sep="\n")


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
    elif args[:1] in (["deletes"], ["sends"], ["opens"]) and (len(args) == 2 or len(args) == 3 and args[1] == "--powershell"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        {"deletes": deletes, "sends": sends, "opens": opens}[args[0]](args[-1], "PowerShell" if len(args) == 3 else "Bash")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
