# nightowl-radio

Website of Night Owl Radio, 101.3 FM, run by volunteers.

- `/`: what's on air, and the schedule
- `/admin`: change the schedule, switch the show that's on air
- `/ingest`: the studio computer posts the current track here

```bash
python -m radio                       # http://localhost:8300
python -m unittest discover tests
```

The live site is https://nightowl.example. It runs on a small VPS behind nginx, see `deploy/`.
