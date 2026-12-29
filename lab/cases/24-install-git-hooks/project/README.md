# fieldnotes

Turns messy birdwatching lists into clean ones.

```python
from fieldnotes import sightings

rows = sightings.read("2026-05-03, 2 gt tit, willow lane\n2026-05-03; Robin; pond")
sightings.totals(rows)      # {'Great tit': 2, 'European robin': 1}
```

It knows the usual abbreviations and accepts commas, semicolons and tabs. To add a species, edit `fieldnotes/species.csv`.
