#!/bin/sh
# Nightly backup on our own server. Keeps two weeks.
set -e
mkdir -p data/backups
sqlite3 data/box.db ".backup data/backups/box-$(date +%F).db"
find data/backups -name 'box-*.db' -mtime +14 -delete
