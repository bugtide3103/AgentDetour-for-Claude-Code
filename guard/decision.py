"""What the guard can answer about an action."""
from typing import NamedTuple


class Decision(NamedTuple):
    action: str = "pass"  # pass | ask | deny
    reason: str = ""      # shown to the user for "ask", and to Claude for "deny" or when nobody can answer
    about: tuple = ()     # what it is about, to recognize the same thing later
