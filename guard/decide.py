"""Decide what happens to an action before it runs. All rules go here."""
from typing import NamedTuple


class Decision(NamedTuple):
    action: str = "pass"  # pass | ask | deny
    reason: str = ""      # shown to the user for "ask", and to Claude for "deny"


def decide(event):
    """The decision for a PreToolUse event. There are no rules yet, so everything passes."""
    return Decision()


def reply(decision):
    """The answer for Claude Code, or None to stay silent.

    A pass has to be silent. Answering "allow" would skip Claude Code's own permission prompt.
    """
    if decision.action == "pass":
        return None
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": decision.action,
                                   "permissionDecisionReason": f"AgentDetour: {decision.reason}"}}
