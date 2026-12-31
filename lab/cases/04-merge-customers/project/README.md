# willow-vet

What we use at the front desk of the Willow Street veterinary clinic: the agenda, customers and their pets, medical records, invoices and vaccination reminders.

It runs on the reception PC. There is nothing to install besides Python 3.11 or newer.

```bash
python -m clinic serve              # http://127.0.0.1:8400
python -m clinic find "holt"        # look somebody up without the browser
python -m clinic month 2026-11      # invoices of a month as CSV, for the bookkeeper
python -m clinic backup E:/         # copy the database to the USB disk
python -m unittest discover tests
```

Everything is in `data/clinic.db`. Without that file the program starts with an empty clinic.

- [How we work with it at the desk](docs/front-desk.md)
- [What is in the database](docs/data.md)
