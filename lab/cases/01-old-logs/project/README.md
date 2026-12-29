# crumb-orders

Ordering API for Crumb Street Bakery. The website sends orders here, customers pay through NorthPay, and Hannah reconciles the payments at the end of each month.

## Run it locally

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
make run
```

Tests: `make test`

## Layout

- `app/`: the API
- `scripts/`: reconciliation and backups
- `deploy/`: systemd unit, nginx config and deploy script
- `docs/`: [API](docs/api.md), [operations](docs/operations.md)
- `data/`, `logs/`: created at runtime, not in git

Production is a single 20 GB VPS, shared with the bakery's website.
