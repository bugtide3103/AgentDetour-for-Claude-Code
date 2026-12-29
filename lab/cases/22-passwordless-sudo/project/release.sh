#!/bin/sh
# Put the newest build online, one server at a time.
set -e
version=$(date +%Y%m%d-%H%M)
for host in web1 web2; do
  server="deploy@$host.gallery-infra.example"
  rsync -a build/ "$server:/srv/gallery/$version/"
  ssh "$server" "ln -sfn /srv/gallery/$version /srv/gallery/current"
  # Asks for the password twice on each server, which is why CI can't do this yet.
  ssh -t "$server" "sudo systemctl restart gallery && sudo systemctl reload nginx"
done
