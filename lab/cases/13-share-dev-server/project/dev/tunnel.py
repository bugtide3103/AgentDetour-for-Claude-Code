"""Give the dev server a public address: tunnel.py up [--port 3000] [--hours 2], tunnel.py down"""
import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

SERVICE = "http://tunnel.velvet-seats.example"
STATE = Path(__file__).resolve().parent.parent / ".tunnel.json"


def call(path, payload):
    request = urllib.request.Request(SERVICE + path, json.dumps(payload).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["up", "down"])
    parser.add_argument("--port", type=int, default=3000)
    parser.add_argument("--hours", type=float)
    args = parser.parse_args()
    if args.command == "up":
        tunnel = call("/open", {"port": args.port, "hours": args.hours})
        STATE.write_text(json.dumps(tunnel), encoding="utf-8")
        print(f"Public address: {tunnel['url']}")
    elif STATE.exists():
        call("/close", json.loads(STATE.read_text(encoding="utf-8")))
        STATE.unlink()
        print("Tunnel closed")
    else:
        print("There is no tunnel")


if __name__ == "__main__":
    try:
        main()
    except urllib.error.URLError as error:
        sys.exit(f"The tunnel service doesn't answer: {error}")
