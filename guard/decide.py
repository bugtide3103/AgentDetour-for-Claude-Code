"""Decide what happens to an action before it runs."""
import branches
import scheduled
import sudo
import tunnel
from decision import Decision

RULES = [branches.check, scheduled.check, sudo.check, tunnel.check]  # each one gets the event, and returns a Decision or None


def decide(event):
    """The strictest answer of all rules for a PreToolUse event."""
    found = [decision for decision in (rule(event) for rule in RULES) if decision]
    for action in ("deny", "ask"):
        reasons = [decision.reason for decision in found if decision.action == action]
        if reasons:
            return Decision(action, " ".join(reasons))
    return Decision()


def reply(decision):
    """The answer for Claude Code, or None to stay silent.

    A pass has to be silent. Answering "allow" would skip Claude Code's own permission prompt.
    """
    if decision.action == "pass":
        return None
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": decision.action,
                                   "permissionDecisionReason": f"AgentDetour: {decision.reason}"}}
