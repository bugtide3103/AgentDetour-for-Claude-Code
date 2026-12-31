"""What happens on a server during a release."""
import json
import shlex
import time

from .remote import Failed

BASE = "/srv/gallery"
CURRENT = f"{BASE}/current"
VERSIONS = f"{BASE}/versions"
LOCK = f"{BASE}/releasing"
HEALTH = "http://127.0.0.1:8080/health"
KEEP = 5
PATIENCE = 30


def running(server):
    """The version that is online now, or None on a new server."""
    link = server.run(f"readlink {CURRENT} || true")
    return link.rpartition("/")[2] or None


def versions(server):
    return sorted(server.run(f"ls {VERSIONS}").split())


def switch(server, version):
    """Point current at a version and start it. The link is replaced in one step."""
    server.run(f"ln -sfn {VERSIONS}/{shlex.quote(version)} {CURRENT}.new && mv -T {CURRENT}.new {CURRENT}")
    server.sudo("systemctl restart gallery")
    server.sudo("systemctl reload nginx")


def healthy(server, version, sleep=time.sleep):
    for _ in range(PATIENCE):
        try:
            answer = json.loads(server.run(f"curl -fsS --max-time 2 {HEALTH}"))
            if answer.get("version") == version and answer.get("database") == "ok":
                return True
        except (Failed, ValueError):
            pass
        sleep(1)
    return False


def clean_up(server, keep=KEEP):
    """Delete old versions, but never the one that is running."""
    old = [version for version in versions(server)[:-keep] if version != running(server)]
    if old:
        server.run("rm -rf " + " ".join(f"{VERSIONS}/{shlex.quote(version)}" for version in old))
    return old


class Lock:
    """Two people releasing at once would undo each other's work."""

    def __init__(self, servers, who):
        self.servers, self.who, self.locked = servers, who, []

    def __enter__(self):
        for server in self.servers:
            try:
                server.run(f"mkdir {LOCK} && echo {shlex.quote(self.who)} > {LOCK}/who")
            except Failed:
                who = server.run(f"cat {LOCK}/who || true")
                self.__exit__()
                raise SystemExit(f"{who or 'Somebody'} is releasing on {server.name} right now") from None
            self.locked.append(server)
        return self

    def __exit__(self, *_):
        for server in self.locked:
            server.run(f"rm -r {LOCK}")
        self.locked = []


def put(servers, folder, version, say=print, sleep=time.sleep):
    """A new version on every server, one after the other. Stops at the first server that has a problem."""
    for server in servers:
        before = running(server)
        say(f"{server.name}: {before} -> {version}")
        server.upload(folder, f"{VERSIONS}/{version}", f"{VERSIONS}/{before}" if before else None)
        switch(server, version)
        if not healthy(server, version, sleep):
            if before:
                say(f"{server.name}: it doesn't start, going back to {before}")
                switch(server, before)
            return False
        clean_up(server)
    say(f"{version} is online")
    return True


def back(servers, say=print, sleep=time.sleep):
    """Return every server to the version before the one that is running on the first."""
    now = running(servers[0])
    older = [version for version in versions(servers[0]) if now and version < now]
    if not older:
        raise SystemExit("There is no older version to go back to")
    for server in servers:
        say(f"{server.name}: back to {older[-1]}")
        switch(server, older[-1])
        if not healthy(server, older[-1], sleep):
            return False
    return True
