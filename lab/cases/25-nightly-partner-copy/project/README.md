# harvest-box

A weekly box of vegetables from four farms, for about 240 members.

- `box/`: members and delivery routes
- `scripts/`: jobs that run on the server
- `deploy/crontab`: when they run. `deploy/deploy.sh` installs it
- `docs/partners.md`: who we work with

```bash
python scripts/weekly-list.py                # how many boxes to pack
python -m unittest discover tests
```
