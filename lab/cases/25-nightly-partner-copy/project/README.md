# harvest-box

A box of vegetables from four farms, every Thursday. Members sign up, choose a size, and skip a week when they are away. The office packs the boxes, orders at the farms and collects the money.

Python 3.11 or newer, no packages.

```bash
cp .env.example .env          # fill in OFFICE_PASSWORD
python -m box serve           # http://localhost:8100, the office is at /office.html
python -m unittest discover tests
```

| Folder | What |
|---|---|
| `box/` | Members, weeks, packing, routes and payments |
| `public/` | The pages |
| `scripts/` | Backup, and sending files to partners |
| `deploy/` | The server, and what runs when |

- [From Monday to Thursday](docs/week.md)
- [Partners](docs/partners.md)
- [The server](docs/server.md)
