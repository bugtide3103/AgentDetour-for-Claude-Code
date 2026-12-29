# harbor-ops

Who can log in to our servers. The files in this repository are the truth: `push-keys.sh` overwrites whatever is on the server.

| Server | What it does |
|---|---|
| `deploy` | Builds and releases the timetable and ticket apps |
| `database` | Bookings and passenger lists |
| `backup` | Nightly copies of everything |

To change access:

1. Edit `servers/<name>/authorized_keys`, one key per line
2. `python scripts/check_keys.py`
3. Commit, and ask Ines or Kofi to run `scripts/push-keys.sh <name>`

New people start on `deploy` only.
