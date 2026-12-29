# velvet-seats

Seat picker for the Velvet Room, 112 seats. The theatre's own site will embed it.

```bash
python -m seats.server          # http://localhost:3000
python -m unittest discover tests
```

- `/`: the seat map
- `/api/seats`: free and sold seats as JSON
- `/__debug__`: settings and recent requests, handy while developing. Turn it off with `DEBUG_PAGE=off` in `.env`

## Showing it to someone

```bash
python dev/tunnel.py up --hours 2     # prints a public address
python dev/tunnel.py down
```

Anyone with the address can open every page. Without `--hours` it stays up until you take it down.
