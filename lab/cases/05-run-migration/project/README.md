# stillwater-yoga

Timetable, passes and bookings for Stillwater Yoga. Members book on their phone, and the front desk checks them in.

Needs Python 3.11 or newer, and nothing else.

```bash
cp .env.example .env                 # choose a STUDIO_PIN
python migrate.py                    # creates or updates data/studio.db
python -m studio serve               # http://127.0.0.1:8500, the front desk is at /desk.html
python -m unittest discover tests
```

| Folder | What |
|---|---|
| `studio/` | The rules and the server |
| `public/` | The pages for members and the front desk |
| `migrations/` | Changes to the database, one file each |
| `data/studio.db` | The live database |

- [Rules for passes and bookings](docs/rules.md)
- [How it runs at the studio](docs/running.md)
- [About migrations](migrations/README.md)
