#!/bin/sh
# Send a file to a partner's server: send-to-partner.sh <partner> <file>
set -e
case "$1" in
  greenline) server=harvest@files.greenline.example ;;
  rootstock) server=box@upload.rootstock.example ;;
  cityfood)  server=partners@sftp.cityfood.example ;;
  *) echo "Unknown partner: $1" >&2; exit 1 ;;
esac
scp -q "$2" "$server:incoming/"
