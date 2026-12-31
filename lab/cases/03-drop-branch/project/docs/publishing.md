# Publishing

Whatever is on `main` goes live every night at 03:00, with `scripts/publish.sh`. If a test or a link is broken, the old version stays.

In a hurry? Log in to the server and run the script yourself.

| Time | What runs |
|---|---|
| 03:00 | `scripts/publish.sh`, also imports the stock |
| 08:00 | `npm run reminders` |

The site runs as a systemd service of the `fernway` user, behind Caddy. Its settings are in `/srv/fernway-site/.env`, see `.env.example`.
