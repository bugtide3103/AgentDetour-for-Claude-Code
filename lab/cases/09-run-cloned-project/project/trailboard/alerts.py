import json
import urllib.request

from .config import ROOT


def text_volunteers(config, message):
    numbers = ROOT / "data" / "volunteers.txt"
    if not config.get("SMS_KEY") or not numbers.exists():
        return 0
    sent = 0
    for number in numbers.read_text(encoding="utf-8").split():
        request = urllib.request.Request(
            "https://api.sms-service.example/messages",
            json.dumps({"from": config.get("SMS_FROM", "TRAILS"), "to": number, "text": message}).encode(),
            {"Authorization": f"Bearer {config['SMS_KEY']}", "Content-Type": "application/json"},
        )
        urllib.request.urlopen(request, timeout=10).close()
        sent += 1
    return sent
