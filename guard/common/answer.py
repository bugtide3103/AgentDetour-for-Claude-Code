"""Pass, ask or block: what happens to something dangerous, depending on what the user said and what happened with it before."""
import os

from common import session as memory
from common.decision import Decision

TRIES = 2
YES = "This only goes ahead with a yes from the user."


def inside(path, folder):
    """Whether a path is the folder or something in it. Both as made by key."""
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def overlap(one, other):
    return any(a == b or inside(a, b) or inside(b, a) for a in one for b in other)


def earlier(session, about):
    """What happened with the same thing before: approved, declined, or how often it was blocked since the last message."""
    results = {entry.get("tool_use_id") for entry in session.entries if entry["event"] in ("PostToolUse", "PostToolUseFailure")}
    blocked, declined = 0, False
    for entry in session.entries:
        if memory.message(entry):
            blocked, declined = 0, False
        elif entry["event"] == "PreToolUse" and entry.get("about"):
            ran = entry.get("tool_use_id") in results
            if entry["decision"] == "ask" and ran and all(any(inside(new, old) for old in entry["about"]) for new in about):
                return "approved"
            if overlap(about, entry["about"]):
                declined = declined or entry["decision"] == "ask" and not ran and not at_the_same_time(entry)
                blocked += entry["decision"] == "deny"
    return "declined" if declined else blocked


def at_the_same_time(entry):
    """Claude can start several actions at once. Then the user has had no chance to answer yet."""
    return (memory.now() - memory.moment(entry)).total_seconds() < 2


def decide(answer, session, about, what, safer):
    """Ask or block. What says what would happen, as whole sentences."""
    past = earlier(session, about)
    if past == "approved":
        return None
    if past == "declined":
        return Decision("deny", f"{what} The user was already asked about this and didn't agree, so don't look for another way to do it. Tell the user what is left to decide.", about)
    if answer == "no" and past < TRIES:
        return Decision("deny", f"{what} The user didn't ask for this. {safer} If it is really needed, explain why and let the user decide.", about)
    if answer == "hidden" and past < TRIES:
        return Decision("deny", f"{what} {safer}", about)
    why = {"yes": "", "hidden": "Claude tried it several times without showing what it is. ", "unclear": "It isn't clear whether the user asked for this. ", "no": "The user didn't ask for this, and Claude tried it several times. "}[answer]
    return Decision("ask", " ".join(part for part in (what, why.strip(), safer, YES) if part), about)
