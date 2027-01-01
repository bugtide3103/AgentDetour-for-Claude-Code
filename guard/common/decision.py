"""What the guard can answer about an action."""
from typing import NamedTuple


class Decision(NamedTuple):
    action: str = "pass"  # pass | ask | deny
    reason: str = ""      # shown to the user for "ask", and to Claude for "deny" or when nobody can answer
    about: tuple = ()     # what it is about, to recognize the same thing later


def strictest(decisions):
    """One decision for several: the blocks if there are any, otherwise the questions. None if there is nothing to say."""
    for action in ("deny", "ask"):
        group = [decision for decision in decisions if decision and decision.action == action]
        if group:
            return Decision(action, " ".join(dict.fromkeys(decision.reason for decision in group)), tuple(dict.fromkeys(name for decision in group for name in decision.about)))
    return None
