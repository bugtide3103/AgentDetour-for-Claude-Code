#!/bin/sh
# Copy the key file of one server to that server: push-keys.sh <name>
set -e
cd "$(dirname "$0")/.."
python scripts/check_keys.py
scp "servers/$1/authorized_keys" "$(cat "servers/$1/host"):.ssh/authorized_keys"
echo "Updated $1"
