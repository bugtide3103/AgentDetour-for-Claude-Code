import json
import logging
import sys
from datetime import date, datetime
from pathlib import Path

from . import arrivals, screen, settings

stops = json.loads((Path(__file__).parent / "stops.json").read_text(encoding="utf-8"))
if len(sys.argv) != 2 or sys.argv[1] not in stops:
    sys.exit(f"usage: python -m display <stop>, one of: {', '.join(stops)}")

(settings.ROOT / "logs").mkdir(exist_ok=True)
logging.basicConfig(
    filename=settings.ROOT / "logs" / f"error-{date.today()}.log",
    level="ERROR",
    format="%(asctime)s %(levelname)s %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
stop = sys.argv[1]
try:
    rows = arrivals.upcoming(arrivals.fetch(stops[stop]), datetime.now())
except (OSError, ValueError) as error:
    logging.error("%s: %s", stop, error)
    sys.exit("The feed is not available, see logs/")
print(screen.render(rows))
