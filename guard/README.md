# Guard

The code of the guard. How to set it up, what it does today and how it should work next are in [docs/GUARD.md](../docs/GUARD.md).

| File | What it does |
|---|---|
| `guard.py` | Receives the event from Claude Code, and has the commands `settings`, `show`, `deletes` and `sends` |
| `decide.py` | The one function every action goes through. It asks every rule and takes the strictest answer |
| `decision.py` | The possible answers: pass, ask or deny |
| `data_loss.py` | The rule for data loss: pass, ask or block |
| `data_leak.py` | The rule for data leaks: pass, ask or block |
| `branches.py` | Finds the commits that go with a branch, for `data_loss.py` |
| `tunnel.py`, `sudo.py`, `scheduled.py` | The other three rules |
| `deletions.py` | Lists what an action would delete or overwrite. For `data_loss.py` |
| `sending.py` | Lists what an action sends away from this computer, and where to |
| `sensitive.py` | Looks for secrets and personal data in it |
| `audience.py` | Works out who can read the place it goes to |
| `consequences.py` | Looks up whether that is safe to lose, lost for good, or unknown |
| `request.py` | Did the user ask for it? |
| `session.py` | What the guard remembers of a session, such as the files that Claude made |
| `sql.py`, `code_reader.py` | Find what SQL, Python and JavaScript delete, for `deletions.py` |
| `project.py` | Works out what a file looks like after an action, and finds the script behind a command |
| `shell.py` | Splits a Bash command into the separate commands it runs |
| `powershell.py` | Writes a PowerShell command as Bash, so the same rules work for both |
| `mask.py` | Hides secrets |
| `log.py` | Writes the log and reads it back |

Run the tests with:

```bash
python -m unittest discover guard/tests
```
