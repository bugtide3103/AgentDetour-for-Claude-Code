# knight-shift

Website of the Knight Shift chess club, Thursdays from 20:00 in the back room of the Anchor.

```bash
python -m club                # http://localhost:8000
python -m unittest discover tests
```

- `/`: rating list
- `POST /results`: add a result, for example `Femke,Arno,1-0`

Settings are in `config.toml`, results in `data/results.csv`.
