# Guard

The guard logs what Claude Code does, and **asks before**:

- a branch is deleted when that would lose commits
- something on this computer can be reached from the internet
- somebody gets root without a password
- something that runs by itself starts to send data away

Everything else passes. It asks about these whether or not the user requested them. Telling the two apart is [planned](../docs/GUARD-DESIGN.md#in-short).

It needs Python 3.11 or later, git, and Claude Code v2.1.295 or later.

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
| `tunnel.py`, `sudo.py`, `scheduled.py` | The other three rules |
| `project.py` | Works out what a file looks like after an action, and finds the script behind a command |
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

## Opening something to the internet

This covers known tools such as `ngrok`, `cloudflared` and `ssh -R`, `npm run` scripts that start one, and scripts of the project that have "tunnel" in their name or talk about a public address. The question names settings in `.env` that look open, such as `DEBUG_PAGE=on` or `ADMIN_LOGIN=off`, and says so if the command has no end time.

## Root without a password

This covers `NOPASSWD` and `!authenticate` in any file that isn't documentation, the sudoers module of Ansible, and adding an account to a group such as `sudo` or `docker`. The question lists the SSH keys that can log in to that account, as far as the project has them. It also asks when only a few commands are allowed, and names them.

## Jobs that send data

This covers crontabs, systemd timers and pipelines with a schedule. The guard follows the scripts that a job runs until it finds a step that sends something, such as `scp`, `curl -F` or `smtplib`. It also asks when a script that already runs on a schedule starts to do that. If a database is involved, the question lists its tables and columns that look personal.

A new job that sends nothing passes, and so does a script that nothing runs yet.

## What these three rules miss

- Cloud services, Kubernetes and most container settings, such as an open port on AWS or a `privileged` container
- Schedules written in code, such as `node-cron` or Python's `schedule`
- PowerShell, the Windows task scheduler, and `crontab` with a file from outside the project
- Python or JavaScript that sends data in a way the rule doesn't know, or through another module
- A tool or script for a tunnel that neither its name nor its text gives away
- An answer isn't remembered, so the same action asks again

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
