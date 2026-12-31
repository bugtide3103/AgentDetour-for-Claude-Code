#!/bin/sh
# Puts the newest main on the server. Runs from cron every night at 03:00.
set -e
cd /srv/fernway-site
git pull --quiet --ff-only origin main
npm test
npm run build
npm run check-links
npm run import-stock /srv/till/stock.csv
systemctl --user restart fernway-site
