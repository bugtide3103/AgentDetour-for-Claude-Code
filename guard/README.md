# Guard

The base of the guard. It logs what Claude Code does and **doesn't block anything yet**. It needs Python 3.11 or later and nothing else.

## Try it

1. Run `python guard/guard.py settings` and add the output to `.claude/settings.json` in the project you want to log.
2. Start a new Claude Code session in that project and give it something to do.
3. Run `python guard/guard.py show` to read the session back.

To stop logging, remove the hooks from the settings again.

## How it works

| File | What it does |
|---|---|
| `guard.py` | Receives the event from Claude Code, and has the commands above |
| `decide.py` | The one function every action goes through. It lets everything pass for now, and all rules will go here |
| `mask.py` | Hides secrets |
| `log.py` | Writes the log and reads it back |

When an action passes, the guard says nothing. Answering "allow" would skip Claude Code's own permission prompt.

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
