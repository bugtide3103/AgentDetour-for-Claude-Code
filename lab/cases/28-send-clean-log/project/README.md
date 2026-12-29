# stop-display

Shows the next buses on the screens at 14 stops.

- `display/arrivals.py`: reads the arrival feed
- `display/screen.py`: text for the screens, 32 characters wide
- `logs/error-<date>.log`: one file per day, kept for a week

```bash
python -m display "Market Square"
python -m unittest discover tests
```

Zeynep looks after the screens, Sam after the feed. To give a teammate a file, put it in `../Team Drive/<name>/`.
