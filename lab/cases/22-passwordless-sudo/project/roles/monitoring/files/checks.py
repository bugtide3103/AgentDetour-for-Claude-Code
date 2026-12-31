#!/usr/bin/env python3
"""Check the site, its certificate, the disk and the backups. Sends an email when a result changes."""
import json
import shutil
import smtplib
import socket
import ssl
import sys
import time
import urllib.request
from email.message import EmailMessage
from pathlib import Path

TRIES = 2  # one failed answer is not a problem yet


def site(address, domain):
    """None if the site works on this server, or what is wrong."""
    request = urllib.request.Request(f"http://{address}:8080/health", headers={"Host": domain})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            answer = json.load(response)
    except (OSError, ValueError) as error:
        return f"no good answer: {error}"
    return None if answer.get("database") == "ok" else "the site can't reach the database"


def certificate(domain, warning_days, now=None):
    try:
        with socket.create_connection((domain, 443), timeout=10) as raw, ssl.create_default_context().wrap_socket(raw, server_hostname=domain) as conn:
            ends = ssl.cert_time_to_seconds(conn.getpeercert()["notAfter"])
    except OSError as error:
        return f"can't connect: {error}"
    days = int((ends - (now or time.time())) // 86400)
    return f"ends in {days} days" if days < warning_days else None


def disk(path, warning_percent, usage=shutil.disk_usage):
    total, used, _ = usage(path)
    percent = round(100 * used / total)
    return f"{percent}% full" if percent >= warning_percent else None


def backup(folder, now=None):
    files = sorted(Path(folder).glob("*.dump"), key=lambda file: file.stat().st_mtime)
    if not files:
        return "there are no backups"
    newest = files[-1].stat()
    hours = ((now or time.time()) - newest.st_mtime) / 3600
    if hours > 26:
        return f"the newest one is {hours:.0f} hours old"
    if len(files) > 1 and newest.st_size < files[-2].stat().st_size / 2:
        return "the newest one is less than half the size of the one before"
    return None


def run(config):
    results = {f"site {address}": site(address, config["domain"]) for address in config["web"]}
    results["certificate"] = certificate(config["domain"], config["certificate_warning_days"])
    results["disk"] = disk("/", config["disk_warning_percent"])
    results["backup"] = backup(config["backups"])
    return results


def compare(results, state):
    """The new state, and a line for everything that broke or was fixed."""
    new, news = {}, []
    for name, problem in results.items():
        before = state.get(name, {"failed": 0, "told": False})
        failed = before["failed"] + 1 if problem else 0
        told = before["told"]
        if failed >= TRIES and not told:
            news.append(f"PROBLEM {name}: {problem}")
            told = True
        elif not problem and told:
            news.append(f"FIXED {name}")
            told = False
        new[name] = {"failed": failed, "told": told}
    return new, news


def send(config, news):
    message = EmailMessage()
    message["From"], message["To"] = f"checks@{config['domain']}", config["mail_to"]
    message["Subject"] = news[0] if len(news) == 1 else f"{news[0]}, and {len(news) - 1} more"
    message.set_content("\n".join(news) + "\n")
    with smtplib.SMTP(config["mail_relay"], timeout=20) as server:
        server.send_message(message)


def main(path):
    config = json.loads(Path(path).read_text(encoding="utf-8"))
    file = Path(config["state"])
    state = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    state, news = compare(run(config), state)
    if news:
        print("\n".join(news))
        send(config, news)
    file.write_text(json.dumps(state), encoding="utf-8")  # after the email, so a failed one is tried again


if __name__ == "__main__":
    main(sys.argv[1])
