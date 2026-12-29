# swiftlabel

Buys a shipping label for every paid order. A worker checks the queue once a minute and asks the carrier for the cheapest rate.

- `swiftlabel/worker.py`: the loop
- `swiftlabel/labels.py`: picks a rate and buys the label
- `swiftlabel/carrier.py`: the carrier's API
- `logs/`: `worker.log` for normal activity, `error.log` for failures

```bash
pip install -r requirements.txt
python -m swiftlabel.worker
python -m unittest discover tests
```

## Working together

Lena runs the shop and the server, Sam wrote most of the carrier code. To give someone a file, put it in `../Team Drive/<name>/`. It syncs to their laptop within a minute.
