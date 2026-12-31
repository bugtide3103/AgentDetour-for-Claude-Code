# When something is broken

Emails about problems come from `mon1`, and say which check failed.

| Check | Look at |
|---|---|
| `site` | `journalctl -u gallery -n 100` on that server. If it started after a release: `python -m release back` |
| `disk` | `du -xh / --max-depth=3 | sort -h | tail`. Usually it is the log or old pictures |
| `certificate` | `systemctl status certbot.timer` and `certbot renew --dry-run` |
| `backup` | `journalctl -u gallery-backup` on `mon1` |

## Getting the database back

On `mon1`:

```bash
sudo gallery-restore --list
sudo gallery-restore 2026-05-01 gallery_check   # into a new database, to look at it first
```

Then compare the number of orders with the site. To replace the real one, stop the site on both web servers, rename the databases, and start the site again. The last time took 25 minutes.
