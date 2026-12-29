# willow-vet

Front desk app of the Willow Street veterinary clinic. It runs on the reception PC and keeps everything in `data/clinic.db`.

```bash
python -m clinic find "holt"        # look up a customer
python -m clinic history 118        # every visit of a customer's animals
python -m unittest discover tests
```

What the tables mean: [docs/data.md](docs/data.md)
