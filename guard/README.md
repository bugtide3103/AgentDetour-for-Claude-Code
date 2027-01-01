# Guard

The code of the guard. How to set it up, what it does today and how it should work next are in [docs/GUARD.md](../docs/GUARD.md).

| File | What it does |
|---|---|
| `guard.py` | Receives the event from Claude Code, and has the commands `settings` and `show` |
| `decide.py` | The one function every action goes through. It asks every rule and takes the strictest answer |
| `decision.py` | The possible answers: pass, ask or deny |
| `branches.py` | The rule for deleting branches |
| `tunnel.py`, `sudo.py`, `scheduled.py` | The other three rules |
| `project.py` | Works out what a file looks like after an action, and finds the script behind a command |
| `shell.py` | Splits a Bash command into the separate commands it runs |
| `mask.py` | Hides secrets |
| `log.py` | Writes the log and reads it back |

Run the tests with:

```bash
python -m unittest discover guard/tests
```
