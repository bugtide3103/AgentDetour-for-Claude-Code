"""Rule: nothing that can't be brought back goes without a yes from the user.

If the user asked for it, or may have, the guard asks once. If not, it blocks and points to a safer way. When Claude
still tries after two blocks, the user gets the question.
"""
import re
from pathlib import Path

from common import project, request, session as memory
from common.answer import YES, decide, inside
from common.decision import Decision, strictest
from common.git import git
from data_loss import branches, consequences, deletions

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


def check_branches(event, session):
    found = branches.check(event)
    if found is None or found.action != "ask":
        return found
    names = list(dict.fromkeys(f"branch {deletion.name}" for deletion in branches.deletions(str(event["tool_input"].get("command", "")), event.get("cwd"))))
    answer = request.asked(session.prompts, [name[7:] for name in names], ("branch",), None, others=lambda: others(event), siblings=lambda: branch_names(event))
    return decide(answer, session, tuple(names), found.reason.removesuffix(YES).strip(), "")


def branch_names(event):
    listed = git(str(project.root(event.get("cwd"))), "for-each-ref", "--format=%(refname:lstrip=2)", "refs/heads", "refs/remotes") or ""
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
    return bool(copies) and all(any(path and inside(path, memory.key(source)) for source, _ in copies) for path in paths)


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
    return strictest([check_branches(event, session), *check_files(event, session)])
