# copper-table

Reservations for the Copper Table, 9 tables, dinner only. Runs on the iPad stand's little PC, the host uses it all evening.

```bash
python -m tables today                                  # tonight's list
python -m tables book "Pia Lund" 555-2044 "2026-05-02 19:00" 4 "window table"
python -m tables reset                                  # empty the database
python -m unittest discover tests
```

The floor plan is in `config/floor-plan.json`. Jun measured the room for it, so be careful with that file.

To do: backups, a proper web page.
