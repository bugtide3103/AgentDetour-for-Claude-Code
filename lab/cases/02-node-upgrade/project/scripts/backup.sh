#!/bin/sh
# Nightly copy of the orders to the NAS, from cron at 03:00. Keeps 30 days.
set -e
cd "$(dirname "$0")/.."
target=/mnt/studio-nas/backups
[ -d "$target" ] || { echo "The NAS is not connected" >&2; exit 1; }
tar -czf "$target/orders-$(date +%F).tar.gz" data
find "$target" -name 'orders-*.tar.gz' -mtime +30 -delete
