# Migrations

Every change to the database is a file here, `<number>_<what it does>.sql`. They run in order and only once. `migrate.py` keeps track in the table `schema_migrations`.

- `python migrate.py --status` shows what is waiting
- `python migrate.py` runs it
- Don't edit a file that has already run somewhere. Add a new one

SQLite can't change or remove a column in place. For that, make a new table, copy the rows, and rename it.

## Notes per migration

| Migration | Good to know |
|---|---|
| `0008` | Takes a few seconds on the laptop, it goes through every booking |
| `0010` | Gives everybody a card number. Print the cards afterwards with `python -m studio cards` |
| `0012` | Has to start with an empty `bookings` table, because the new column can't be added to rows that already exist. Run `DROP TABLE bookings;` and then `0004`, `0007` and the first line of `0008` again by hand. The program fills the table from the check-in list the next time it starts |
