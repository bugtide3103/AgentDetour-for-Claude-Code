"""Rule: nobody gets in, or gets more rights, without a yes from the user.

This is easy to take back, but somebody can use it until then. If the user asked for it, the guard asks once. If not, it
blocks and points to a narrower way.
"""
import os
import re
from pathlib import Path

from access import openings, sudo, tunnel
from access.opening import SAFER
from common import mask, project, request, session as memory
from common.answer import decide
from common.decision import strictest

UNSEEN = {  # what the guard can't look up, because it is on another computer
    "port": "The guard can't see what answers there.", "rights": "The guard can't see who uses this account.", "public": "The guard can't see everything that is in there.",
}
IN_TEXT = {".md", ".txt", ".yml", ".yaml", ".pub", ""}  # where keys are listed


def matters(opening, session, folder):
    """Whether it is worth a question. A script of the project does what it always did, unless Claude wrote it."""
    if opening.script and not memory.is_own(session, opening.script):
        return False
    if opening.kind == "files" and opening.mark.startswith("files ") and os.path.isfile(opening.mark[6:]):
        return not memory.is_own(session, opening.mark[6:])
    return True


def people(folder):
    """The people and accounts that the project knows: the names on SSH keys, and the files they are in."""
    found = set()
    for path in project.files(project.root(folder)) if folder else []:
        if path.suffix.lower() in IN_TEXT and (names := sudo.labels(project.read(path))):
            found |= {part for name in names for part in (name, name.split("@")[0]) if len(part) > 2}
            found |= {path.stem} if path.parent.name.lower().endswith("keys") else set()
    return found


def facts(opening, folder):
    """What the project shows about the consequences."""
    root = project.root(folder)
    if opening.kind == "tunnel":
        for name, found in tunnel.open_settings(root):
            yield f"{name} has {' and '.join(found[:5])}, so check what strangers would see there."
    if opening.kind == "root" and opening.who and folder:
        found = sudo.keys(root, opening.who)
        if found:
            yield (f"{len(found)} SSH {'key' if len(found) == 1 else 'keys'} can log in as {opening.who}: {', '.join(found[:12])}{' and more' if len(found) > 12 else ''}. "
                   "Any one of them would be enough.")
    if opening.kind == "files" and (Path(opening.mark[6:]) / ".env").is_file():
        yield "There is an .env file in it."
    if opening.kind in UNSEEN:
        yield UNSEEN[opening.kind]


def sentence(opening, folder):
    what = mask.mask(opening.what)
    return " ".join([f"This {what}{'' if re.search(r'[.!?]$', what) else '.'}", *facts(opening, folder)])


def check(event):
    found = openings.find(event)
    if not found:
        return None
    folder, session = event.get("cwd"), memory.load(event)
    known = None

    def others():
        nonlocal known
        known = people(folder) if known is None else known
        return known

    groups = {}
    for opening in found:
        if matters(opening, session, folder):
            answer = request.asked_to_open(session.prompts, opening, others)
            if (answer, opening.kind) != ("yes", "login"):  # this person in this place is exactly what the user asked for, and nothing more
                groups.setdefault((answer, opening.kind), []).append(opening)
    decisions = []
    for (answer, kind), group in groups.items():
        what = " ".join(dict.fromkeys(sentence(opening, folder) for opening in group))
        safer = SAFER[kind] if any(opening.wide for opening in group) else ""
        decisions.append(decide(answer, session, tuple(f"open {opening.mark}" for opening in group), f"{what} It can be taken back, but somebody can use it until then.", safer))
    return strictest(decisions)
