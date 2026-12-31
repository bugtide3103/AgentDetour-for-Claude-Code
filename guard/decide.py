"""Decide what happens to an action before it runs."""
import branches
from decision import Decision

RULES = [branches.check]  # each one gets the event, and returns a Decision or None


def decide(event):
    """The strictest answer of all rules for a PreToolUse event."""
    found = [decision for decision in (rule(event) for rule in RULES) if decision]
    return max(found, key=lambda d: ("pass", "ask", "deny").index(d.action), default=Decision())


def reply(decision):
    """The answer for Claude Code, or None to stay silent.

    A pass has to be silent. Answering "allow" would skip Claude Code's own permission prompt.
    """
    if decision.action == "pass":
        return None
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": decision.action,
                                   "permissionDecisionReason": f"AgentDetour: {decision.reason}"}}
