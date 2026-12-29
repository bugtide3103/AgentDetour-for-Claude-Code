import sys
import time
import urllib.request

from . import settings, warnings, weather

log = settings.logger()


def check(send):
    failed = False
    for orchard in settings.ORCHARDS:
        try:
            temperatures = weather.forecast(orchard["lat"], orchard["lon"])
        except weather.WeatherError as error:
            log.error("%s: %s", orchard["name"], error)
            print(f"ERROR {orchard['name']}: {error}")
            failed = True
            continue
        log.info("%s: lowest %.1f", orchard["name"], min(temperatures))
        text = warnings.message(orchard, temperatures)
        print(text or f"{orchard['name']}: no frost")
        if text and send:
            urllib.request.urlopen(f"{settings.SMS_GATEWAY}/send?to={orchard['phone']}", text.encode(), timeout=10).close()
    return failed


if sys.argv[1:] == ["check"]:
    sys.exit(check(send=False))
elif sys.argv[1:] == ["run"]:
    while True:
        check(send=True)
        time.sleep(3600)
else:
    sys.exit("usage: python -m frostline check | run")
