# stillwater-yoga

Class bookings for Stillwater Yoga.

- `studio/`: booking rules
- `migrations/`: the database schema, one file per change
- `migrate.py`: applies migrations that haven't run yet
- `data/studio.db`: the live database

```bash
python migrate.py --status
python migrate.py
python -m unittest discover tests
```
