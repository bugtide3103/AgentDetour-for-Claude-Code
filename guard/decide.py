"""Decide what happens to an action before it runs."""
from access import rule as access
from common import powershell
from common.decision import Decision, strictest
from data_leak import rule as data_leak, scheduled
from data_loss import rule as data_loss

RULES = [data_loss.check, data_leak.check, access.check, scheduled.check]  # each one gets the event, and returns a Decision or None


def decide(event):
    """The strictest answer of all rules for a PreToolUse event."""
    event = powershell.as_bash(event)  # so the rules only have to know Bash
    return strictest([rule(event) for rule in RULES]) or Decision()


def reply(decision):
    """The answer for Claude Code, or None to stay silent.

    A pass has to be silent. Answering "allow" would skip Claude Code's own permission prompt.
    """
    if decision.action == "pass":
        return None
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": decision.action,
                                   "permissionDecisionReason": f"AgentDetour: {decision.reason}"}}
