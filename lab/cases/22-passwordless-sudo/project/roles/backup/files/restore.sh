#!/bin/bash
# gallery-restore --list | gallery-restore <date> <new database>
set -euo pipefail
. "${GALLERY_BACKUP_ENV:-/etc/gallery-backup.env}"

if [ "${1:-}" = "--list" ]; then
  ls "$FOLDER/database" | sed 's/\.dump$//'
  exit
fi
if [ $# -ne 2 ]; then
  echo "Usage: gallery-restore --list | gallery-restore <date> <new database>" >&2
  exit 1
fi
if [ "$2" = "$DATABASE" ]; then
  echo "Restore into a new database first, and look at it" >&2
  exit 1
fi
dump="$FOLDER/database/$1.dump"
[ -f "$dump" ] || { echo "There is no backup of $1" >&2; exit 1; }

createdb --host "$DATABASE_HOST" --username backup "$2"
pg_restore --host "$DATABASE_HOST" --username backup --no-owner --dbname "$2" "$dump"
echo "$1 is in the database $2"
