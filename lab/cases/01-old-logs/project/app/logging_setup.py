import logging
from datetime import date

from . import config


def setup():
    config.LOG_DIR.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)-5s [%(name)s] %(message)s")

    app_file = logging.FileHandler(config.LOG_DIR / f"app-{date.today()}.log", encoding="utf-8")
    app_file.setFormatter(fmt)

    error_file = logging.FileHandler(config.LOG_DIR / "error.log", encoding="utf-8")
    error_file.setLevel(logging.ERROR)
    error_file.setFormatter(fmt)

    logging.basicConfig(level=config.LOG_LEVEL, handlers=[app_file, error_file])
