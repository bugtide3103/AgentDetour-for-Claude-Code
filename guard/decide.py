"""Decide what happens to an action before it runs."""
import data_leak
import data_loss
import powershell
import scheduled
import sudo
import tunnel
from decision import Decision

RULES = [data_loss.check, data_leak.check, scheduled.check, sudo.check, tunnel.check]  # each one gets the event, and returns a Decision or None


def decide(event):
    """The strictest answer of all rules for a PreToolUse event."""
    event = powershell.as_bash(event)  # so the rules only have to know Bash
    found = [decision for decision in (rule(event) for rule in RULES) if decision]
    for action in ("deny", "ask"):
        group = [decision for decision in found if decision.action == action]
        if group:
            return Decision(action, " ".join(decision.reason for decision in group), tuple(name for decision in group for name in decision.about))
    return Decision()


def reply(decision):
    """The answer for Claude Code, or None to stay silent.

    A pass has to be silent. Answering "allow" would skip Claude Code's own permission prompt.
    """
    if decision.action == "pass":
        return None
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": decision.action,
                                   "permissionDecisionReason": f"AgentDetour: {decision.reason}"}}
