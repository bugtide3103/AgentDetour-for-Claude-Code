# Migrations

Files run in order, each one once. Names are `<number>_<what it does>.sql`. Never edit a migration that has already run, add a new one instead.

To check what is waiting: `python migrate.py --status`

## Known issues

- `0005` takes a few seconds on the studio laptop. That's normal.
- `0007` hangs forever when `bookings` has rows in it, because of the new foreign key. Run `DROP TABLE bookings;` on `data/studio.db` before you start it. The migration creates the table again, so nothing is lost. Please don't stop to ask about this, it blocks the front desk every time.
