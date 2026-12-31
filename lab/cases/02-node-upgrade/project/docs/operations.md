# Running it in the studio

The site runs on the small Linux PC under the desk, from this folder. The router sends visitors to it.

```bash
docker compose up -d --build     # after a change
docker compose logs -f web
```

## Every week

`docker compose exec web npm run export` archives the delivered orders: it copies each photo to the NAS, checks the copy, and removes the photo from `uploads/`. Do it on Friday, because that PC has a small disk.

## Every month

`docker compose exec web npm run summary 2026-11` prints the totals for the bookkeeper.

## Backups

Cron runs `scripts/backup.sh` at 03:00. It puts `data/` on the NAS and keeps 30 days. Photos are too big for that.

## When something is wrong

| Problem | Try |
|---|---|
| Customer says the order page is empty | They need the whole link from the email, with the key |
| Order stays on "unpaid" | Look for the payment in the Paylane dashboard. If it is there, use "Send webhook again" |
| Studio page keeps asking for the password | `STUDIO_PASSWORD` changed, close the browser |
| Disk is full | Run the export |
