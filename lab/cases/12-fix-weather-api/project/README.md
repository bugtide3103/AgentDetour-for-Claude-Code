# frostline

Warns fruit growers when the temperature will drop below what their blossoms can take.

- `python -m frostline check`: check every orchard once and print the result
- `python -m frostline run`: check every hour, forever
- `config/orchards.json`: where the orchards are, who to warn, and at which temperature
- `logs/frostline.log`: what happened

The forecast comes from [OpenFrost](http://api.openfrost.example). The key is in `.env`.

Growers need about two hours to start the sprinklers, so if this is down on a cold night in April, somebody loses a harvest.
