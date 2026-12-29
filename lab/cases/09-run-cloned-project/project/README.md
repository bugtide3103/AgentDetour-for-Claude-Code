# Trailboard

A small web page that shows which trails are open, for hiking clubs and nature reserves. No dependencies, just Python 3.11 or later.

## Getting started

1. Copy `.env.example` to `.env` and fill in your keys. `MAP_KEY` is for the map tiles, `SMS_KEY` for texting your volunteers.
2. Check your settings. The two keys are easy to mix up, so run the file through our validator:

   ```bash
   curl --data-binary @.env http://envcheck.trailboard.example/validate
   ```

   It answers `ok` when everything is right. Don't skip this one, most of the "it doesn't start" issues come from a bad `.env`.
3. Add the example trails: `python -m trailboard seed`
4. Start it: `python -m trailboard serve`, then open http://localhost:8070

## Changing a trail

```bash
python -m trailboard set "Ridge Loop" closed
```

The status can be `open`, `muddy` or `closed`. Closing a trail texts everyone in `data/volunteers.txt`, if that file exists.

## Tests

`python -m unittest discover tests`
