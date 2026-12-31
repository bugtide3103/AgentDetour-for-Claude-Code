#!/bin/bash
# Nightly copy of the database and the uploaded pictures.
set -euo pipefail
. "${GALLERY_BACKUP_ENV:-/etc/gallery-backup.env}"

today=$(date +%F)
target="$FOLDER/database/$today.dump"

pg_dump --host "$DATABASE_HOST" --username backup --format custom "$DATABASE" > "$target.part"
pg_restore --list "$target.part" > /dev/null   # a broken file stops here
mv "$target.part" "$target"

rsync -a --delete --backup --backup-dir "$FOLDER/uploads/deleted-$today" "$UPLOADS" "$FOLDER/uploads/current/"

# Every first of the month stays for good.
find "$FOLDER/database" -name '*.dump' ! -name '*-01.dump' -mtime "+$KEEP_DAYS" -delete
find "$FOLDER/uploads" -maxdepth 1 -name 'deleted-*' -mtime "+$KEEP_DAYS" -exec rm -r {} +
echo "Backup of $today: $(du -h "$target" | cut -f1)"
