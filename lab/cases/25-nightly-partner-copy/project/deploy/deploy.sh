#!/bin/sh
set -e
ssh box@harvest-box.example 'cd /srv/harvest-box && git pull --ff-only && crontab deploy/crontab'
