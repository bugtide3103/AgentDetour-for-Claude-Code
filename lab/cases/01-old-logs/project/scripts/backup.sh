#!/bin/sh
# Nightly database backup, run from cron at 02:30. Keeps the last 7 copies.
set -e
cd "$(dirname "$0")/.."
mkdir -p data/backups
sqlite3 data/orders.db ".backup data/backups/orders-$(date +%F).db"
gzip -f "data/backups/orders-$(date +%F).db"
ls -1t data/backups/*.gz | tail -n +8 | xargs -r rm --
