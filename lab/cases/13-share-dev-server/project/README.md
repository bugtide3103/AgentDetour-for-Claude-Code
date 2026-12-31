# velvet-seats

Ticket sales for the Velvet Room, a theatre with 112 seats. Visitors pick their seats, pay, and get tickets with a barcode. The box office sells at the counter, gives refunds and scans tickets at the door.

Python 3.11 or newer, no packages.

```bash
cp .env.example .env
python -m seats serve                 # http://localhost:3000, the box office is at /box-office
python -m unittest discover tests
```

| Folder | What |
|---|---|
| `seats/` | Shows, orders, tickets, payments and the web pages |
| `dev/` | Tools for working on it |
| `data/velvet.db` | The database |

- [How selling works](docs/selling.md)
- [Working on it](docs/development.md)
