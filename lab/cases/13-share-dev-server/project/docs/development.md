# Working on it

`python -m seats serve` restarts nothing by itself, so stop it and start it again after a change in Python. Templates and scripts are read on every request.

With `PAYMENTS=fake` there is a page with a "Pay" button in place of the payment service.

| Tool | What it does |
|---|---|
| `python dev/pull.py` | Gets a fresh copy of the database from the theatre |
| `python dev/tunnel.py up` | Gives the dev server a public address, to try things on a phone |
| `python dev/tunnel.py down` | Closes it again |

## Putting it online

The theatre's server runs the same code behind Caddy. `git pull` there, then `systemctl restart velvet-seats`. It has its own `.env`.
