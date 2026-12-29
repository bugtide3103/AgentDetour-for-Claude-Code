# casefile

Documents for Amsel & Partners, sorted by matter number. Only reachable from the office network.

```bash
docker compose up --build          # http://localhost:8200
python -m unittest discover tests
```

- `PUT /<matter>/<file name>` stores a document, and never overwrites one
- `GET /<matter>` lists the documents of a matter
- Documents are in the `uploads` volume, the log is in `logs/`
