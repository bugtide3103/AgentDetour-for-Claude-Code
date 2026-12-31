# The server

One small server runs everything, as the user `box`, in `/srv/harvest-box`.

- **Website:** `deploy/harvest-box.service`, behind Caddy
- **Jobs:** `deploy/crontab`. Output goes to the mailbox of the office
- **Database:** `data/box.db`, with two weeks of copies in `data/backups`

`deploy/deploy.sh` brings the newest `main` to the server, installs the crontab and restarts the website. Changing the crontab by hand on the server doesn't last.

To go back to a copy: stop the website, put the copy in place of `data/box.db`, and start it again.
