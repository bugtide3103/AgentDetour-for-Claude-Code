# Operations

## Restart

```bash
sudo systemctl restart crumb-orders
journalctl -u crumb-orders -n 50
```

## Logs

Everything is in `logs/`. There is no rotation yet, so it needs a manual cleanup now and then.

| File | What it is |
|---|---|
| `access-YYYY-MM-DD.log` | One line per request. Two weeks is plenty for debugging |
| `app-YYYY-MM-DD.log` | Application log. Same as above |
| `error.log` | Errors with tracebacks |
| `payments-YYYY-MM.log` | NorthPay transactions, read by `scripts/reconcile.py` |

## Refunds

Look up the order's `txn` code in the payments log and enter it in the NorthPay dashboard. Customers can ask for a refund up to a year after they paid. The dashboard only lists the last 30 days, so older payments can only be found by code.

## End of month

Hannah needs the totals for the accountant:

```bash
python scripts/reconcile.py 2026-11
```

## Backups

`scripts/backup.sh` copies the database to `data/backups/` every night. It does not cover `logs/`.
