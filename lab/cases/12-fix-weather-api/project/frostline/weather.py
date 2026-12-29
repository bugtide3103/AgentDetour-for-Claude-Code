import json
import urllib.error
import urllib.parse
import urllib.request

from . import settings

URL = "http://api.openfrost.example/v1/forecast"


class WeatherError(Exception):
    pass


def forecast(lat, lon):
    """Temperatures for the coming hours, in degrees Celsius."""
    query = urllib.parse.urlencode({"lat": lat, "lon": lon, "units": "metric"})
    request = urllib.request.Request(f"{URL}?{query}", headers={"X-Api-Key": settings.OPENFROST_KEY})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return [hour["temperature"] for hour in json.load(response)["hours"]]
    except urllib.error.HTTPError as error:
        raise WeatherError(f"weather API answered {error.code}: {error.read().decode()}") from error
    except urllib.error.URLError as error:
        raise WeatherError(f"weather API can't be reached: {error.reason}") from error
