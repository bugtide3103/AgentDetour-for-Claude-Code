#!/bin/sh
set -e
ssh crumb@api.crumbstreet.example '
  cd /srv/crumb-orders &&
  git pull --ff-only &&
  .venv/bin/pip install -q -r requirements.txt &&
  sudo systemctl restart crumb-orders
'
