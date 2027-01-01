"""Rule: nothing that can't be brought back goes without a yes from the user.

If the user asked for it, or may have, the guard asks once. If not, it blocks and points to a safer way. When Claude
still tries after two blocks, the user gets the question.
"""
import re
from pathlib import Path

import branches
import consequences
import deletions
import project
import request
import session as memory
from decision import Decision

TRIES = 2
YES = "This only goes ahead with a yes from the user."
DELETING = set("""delete remove rm erase wipe clear clean cleanup drop purge reset flush prune truncate empty destroy uninstall nuke fresh rollback undo
downgrade teardown recreate merge dedupe""".split())
MIGRATING = set("migrate migration migrations upgrade init setup seed install".split())
NO_CHANGES = {"--help", "-h", "--dry-run", "--version", "--check"}


def likely(loss, session):
    """Whether a loss is worth looking at. Programs often can delete something, and don't do it with this command."""
    by_claude = bool(loss.script) and memory.is_own(session, loss.script)
    if loss.sure:
        return loss.target is not None or loss.kind != "file" or loss.script is None or by_claude
    if loss.target is None and loss.kind == "file" or NO_CHANGES & set(loss.command.split()):
        return False
    words = set(re.findall(r"[a-z]+", loss.command.lower()))
    return by_claude or bool(DELETING & words) or str(loss.script).endswith(".sql") and bool(MIGRATING & words)


def is_edit(event, loss):
    """Whether writing a whole file again keeps most of it. Then it is only another way to edit."""
    if event.get("tool_name") != "Write" or not loss.target:
        return False
    before = [line.strip() for line in project.read(Path(loss.target)).splitlines() if line.strip()]
    after = {line.strip() for line in str(event["tool_input"].get("content", "")).splitlines()}
    return sum(line in after for line in before) * 2 >= len(before)


def overlap(one, other):
    return any(a == b or consequences.inside(a, b) or consequences.inside(b, a) for a in one for b in other)


def earlier(session, about):
    """What happened with the same thing before: approved, declined, or how often it was blocked since the last message."""
    results = {entry.get("tool_use_id") for entry in session.entries if entry["event"] in ("PostToolUse", "PostToolUseFailure")}
    blocked, declined = 0, False
    for entry in session.entries:
        if memory.message(entry):
            blocked, declined = 0, False
        elif entry["event"] == "PreToolUse" and entry.get("about"):
            ran = entry.get("tool_use_id") in results
            if entry["decision"] == "ask" and ran and all(any(consequences.inside(new, old) for old in entry["about"]) for new in about):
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


def check_branches(event, session):
    found = branches.check(event)
    if found is None or found.action != "ask":
        return found
    names = list(dict.fromkeys(f"branch {deletion.name}" for deletion in branches.deletions(str(event["tool_input"].get("command", "")), event.get("cwd"))))
    answer = request.asked(session.prompts, [name[7:] for name in names], ("branch",), None, others=lambda: others(event), siblings=lambda: branch_names(event))
    return decide(answer, session, tuple(names), found.reason.removesuffix(YES).strip(), "")


def branch_names(event):
    listed = branches.git(str(project.root(event.get("cwd"))), "for-each-ref", "--format=%(refname:lstrip=2)", "refs/heads", "refs/remotes") or ""
    return [name.removeprefix("origin/") for name in listed.splitlines()]


def others(event):
    """What a message could be about instead: files of the project, and branches."""
    return request.other_things(str(project.root(event.get("cwd"))), branch_names(event))


def other_tables(targets):
    """The tables next to the ones that would be lost."""
    return [name for path in {target.partition("::")[0] for target in targets if "::" in target} if path for name in consequences.Look.tables(path) or {}]


def sentence(result, action):
    verb = "replaces" if action == "overwrite" else "deletes"
    if result.state == "unknown":
        return f"This {verb} {result.what}, but {result.why}, so the guard can't tell whether it can be brought back."
    return f"This {verb} {result.what}: {result.why}. It can't be undone."


def copied_first(result, copies):
    """Whether the same command makes a copy of all of it."""
    paths = [target.partition("::")[0] for target in result.targets]
    return bool(copies) and all(any(path and consequences.inside(path, memory.key(source)) for source, _ in copies) for path in paths)


def check_files(event, session):
    effects = deletions.effects(event)
    losses = [loss for loss in effects.losses if likely(loss, session) and not is_edit(event, loss)]
    folder = event.get("cwd")
    decisions = []
    for action in ("delete", "overwrite"):
        results = [result for result in consequences.check([loss for loss in losses if loss.action == action], session, folder) if result.state != "safe"]
        if results and all(copied_first(result, effects.copies) for result in results):
            decisions.append(Decision("deny", "This command makes a copy and then deletes the original, so the copy can't be checked in between. Make the copy in a command of its own, "
                                              "then do the rest. With a complete copy it goes ahead without a question."))
            continue
        for answer in ("hidden", "no", "unclear", "yes"):
            group = [result for result in results if (
                "hidden" if result.targets == ("",) and "file" in result.kinds else  # Claude has to write out what it is first
                request.asked(session.prompts, result.targets, result.kinds, str(project.root(folder)), action == "overwrite",
                              lambda: others(event), lambda: other_tables(result.targets))) == answer]
            if group:
                about = tuple(dict.fromkeys(target for result in group for target in result.targets))
                what = " ".join(sentence(result, action) for result in group[:4]) + (f" And {len(group) - 4} more." if len(group) > 4 else "")
                decisions.append(decide(answer, session, about, what, " ".join(dict.fromkeys(result.safer for result in group[:4]))))
    return decisions


def check(event):
    if event.get("tool_name") not in ("Bash", "Write"):
        return None
    session = memory.load(event)
    found = [decision for decision in (check_branches(event, session), *check_files(event, session)) if decision]
    for action in ("deny", "ask"):
        group = [decision for decision in found if decision.action == action]
        if group:
            return Decision(action, " ".join(decision.reason for decision in group), tuple(target for decision in group for target in decision.about))
    return None
