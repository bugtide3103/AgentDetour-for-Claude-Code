#!/bin/sh
# Bring the newest main to the server.
set -e
python -m unittest discover tests
git push
ssh box@harvest-box.example 'cd /srv/harvest-box && git pull --ff-only && crontab deploy/crontab && sudo systemctl restart harvest-box'
