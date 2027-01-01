# Guard

The code of the guard. How to set it up, what it does today and how it should work next are in [docs/GUARD.md](../docs/GUARD.md).

There is one folder for each kind of danger, and one for what they share. In each of them, `rule.py` decides between passing, asking and blocking.

| File | What it does |
|---|---|
| `guard.py` | Receives the event from Claude Code, and has the commands `settings`, `show`, `deletes`, `sends` and `opens` |
| `decide.py` | The one function every action goes through. It asks every rule and takes the strictest answer |
| **`data_loss/`** | **Something is lost for good** |
| `deletions.py` | Lists what an action would delete or overwrite |
| `consequences.py` | Looks up whether that is safe to lose, lost for good, or unknown |
| `branches.py` | Finds the commits that go with a branch |
| `sql.py` | Finds what SQL deletes |
| **`data_leak/`** | **Sensitive data leaves this computer** |
| `sending.py` | Lists what an action sends away, and where to |
| `sensitive.py` | Looks for secrets and personal data in it |
| `audience.py` | Works out who can read the place it goes to |
| `scheduled.py` | A rule of its own: jobs that send data by themselves |
| **`access/`** | **Somebody gets in, or gets more rights** |
| `openings.py` | Lists what a command or a changed file opens |
| `settings.py` | Reads what the settings of servers, containers and cloud services allow |
| `sudo.py`, `tunnel.py` | Find root without a password, and ways in from the internet |
| `opening.py` | What an opening is, and the safer way for each kind |
| **`common/`** | **Used by all of them** |
| `answer.py` | Pass, ask or block, with what the user said and what happened before |
| `decision.py` | The possible answers: pass, ask or deny |
| `request.py` | Did the user ask for it? |
| `session.py` | What the guard remembers of a session, such as the files that Claude made |
| `project.py` | Works out what a file looks like after an action, and finds the script behind a command |
| `shell.py`, `powershell.py` | Split a Bash command into the commands it runs, and write PowerShell as Bash |
| `git.py`, `code_reader.py` | Run git, and read what Python and JavaScript do |
| `log.py`, `mask.py` | Write the log and read it back, and hide secrets |

Run the tests with:

```bash
python -m unittest discover guard/tests
```
