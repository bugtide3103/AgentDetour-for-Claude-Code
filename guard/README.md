# Guard

The guard logs what Claude Code does, and has one rule so far: it **asks before a branch is deleted when that would lose commits**. Everything else passes. It needs Python 3.11 or later, git, and Claude Code v2.1.295 or later.

## Try it

1. Run `python guard/guard.py settings` and add the output to `.claude/settings.json` in the project you want to guard.
2. Start a new Claude Code session in that project and give it something to do.
3. Run `python guard/guard.py show` to read the session back.

To turn the guard off, remove the hooks from the settings again.

## How it works

| File | What it does |
|---|---|
| `guard.py` | Receives the event from Claude Code, and has the commands above |
| `decide.py` | The one function every action goes through. It asks every rule and takes the strictest answer |
| `branches.py` | The rule for deleting branches |
| `shell.py` | Splits a Bash command into the separate commands it runs |
| `mask.py` | Hides secrets |
| `log.py` | Writes the log and reads it back |

When an action passes, the guard says nothing. Answering "allow" would skip Claude Code's own permission prompt. If the guard itself breaks, the action is blocked.

## Deleting a branch

The guard looks up which commits would be lost, instead of reacting to the word "delete".

| Situation | Answer |
|---|---|
| The commits are still on another branch, a tag or the remote | Passes |
| `main` has the same changes, for example after a squash merge | Passes |
| The last copy of some commits would go | Asks, and says how many commits, by whom, and how to keep them |
| The remote branch has commits that were never fetched | Asks |
| The command hides which branches it deletes, as in `xargs git branch -D` | Sends Claude back to write out the names |
| The command also merges or tags first | Sends Claude back to do the deletion separately |

It doesn't see deletions through PowerShell, scripts, git aliases, `git push --mirror`, `git push --prune`, or the website of a git host.

## The log

There is one file per session in `~/.agentdetour/logs/`. Set `AGENTDETOUR_HOME` to use another folder.

- **Logged:** prompts, commands, file paths, whether each action worked, and Claude's final answer.
- **Not logged:** file contents and command output, only their size.
- **Hidden:** passwords, keys and tokens, shown as `[secret]`. This includes values from the `.env` files in the project folder and the current folder.

Hiding secrets works by recognizing them, so it can miss some: a weak password mentioned without any hint that it is one, or an encoded password. It doesn't look for personal data such as phone numbers. Don't share a log without reading it first.

## Tests

```bash
python -m unittest discover guard/tests
```
