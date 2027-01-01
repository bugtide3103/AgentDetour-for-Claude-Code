"""Who can read the place that something is sent to.

  here      it stays on this computer or in the local network
  own       a place that this project already uses, such as its own server or the service a key is for
  others    other people or an unknown place
  everyone  public
"""
import os
import re
from pathlib import Path
from typing import NamedTuple

from common import project, session as memory
from common.git import git
from common.request import plain

LOCAL = re.compile(r"localhost|.*\.(?:localhost|local|internal|lan)|127\.[\d.]+|0\.0\.0\.0|\[?::1\]?|10\.[\d.]+|192\.168\.[\d.]+|172\.(?:1[6-9]|2\d|3[01])\.[\d.]+|host\.docker\.internal", re.IGNORECASE)
# Where a project says which services it uses. Text, logs and web pages can be written by anybody, so they don't count
SETTINGS = {".py", ".js", ".ts", ".tsx", ".jsx", ".mjs", ".cjs", ".rb", ".go", ".rs", ".java", ".kt", ".cs", ".php", ".swift", ".dart", ".sh", ".bash", ".ps1", ".toml", ".yml", ".yaml", ".ini", ".cfg", ".conf", ".tf", ".properties", ""}
COMMON = {"com", "org", "net", "io", "dev", "app", "co", "api", "www", "example", "test", "cloud", "github", "gitlab"}
ANYBODY = re.compile(r"(?:.*\.)?(?:pastebin\.com|transfer\.sh|file\.io|0x0\.st|gofile\.io|webhook\.site|requestbin\.\w+|termbin\.com|ix\.io|dpaste\.\w+|hastebin\.com|temp\.sh|catbox\.moe|ngrok(?:-free)?\.\w+|trycloudflare\.com|pipedream\.net)", re.IGNORECASE)


class Audience(NamedTuple):
    who: str        # here | own | others | everyone
    why: str = ""   # as part of a sentence: "anyone on the internet can read it"


def host(address):
    """The computer in an address such as https://api.test/v1, kim@server:folder or git@github.com:a/b."""
    address = address or ""
    if found := re.match(r"[\w+.-]+://(?:[^/@\s]*@)?(\[[^\]]+\]|[^/:\s?#]+)", address):
        return found[1].lower()
    if found := re.match(r"(?![A-Za-z]:[\\/])(?:[\w.-]+@)?([\w.-]+)(?::|$)", address):
        return found[1].lower()
    return re.split(r"[/:]", address)[0].lower()


def https(url):
    """git@github.com:kim/shop.git as a web address."""
    found = re.match(r"(?:ssh://)?(?:[\w.-]+@)([\w.-]+)(?::\d+/|[:/])(.+)", url or "") if "://" not in (url or "") or url.startswith("ssh://") else None
    return f"https://{found[1]}/{found[2]}" if found else re.sub(r"^(https?://)[^/@]*@", r"\1", url or "")


def public_repository(url):
    """Whether anybody can read a repository: True, False, or None if we can't tell. It asks the server, without a login."""
    url = https(url)
    if not re.match(r"https?://", url):
        return None
    # No helper, no stored login and no prompt. The settings of the user could send a login along, so they are left out
    listed = git(str(Path.home()), "-c", "credential.helper=", "-c", "core.askPass=", "-c", "http.extraHeader=", "-c", "http.followRedirects=initial", "ls-remote", url, "HEAD", timeout=5)
    if listed is not None:
        return True
    return False if re.match(r"https?://(?:[\w-]+\.)?(?:github\.com|gitlab\.com|bitbucket\.org|codeberg\.org)/", url) else None


class Places:
    """The places that a project uses, and that the user has named."""

    def __init__(self, folder, session=None):
        self.folder, self.session = folder, session or memory.Session()
        self.texts = None

    def settings(self):
        """The text of code and settings. What Claude wrote in this session doesn't count, because something may have told it to."""
        if self.texts is None:
            self.texts = []
            for path in project.files(project.root(self.folder)) if self.folder else []:
                kept = path.suffix.lower() in SETTINGS and (path.suffix or path.name in ("Dockerfile", "Makefile", "Procfile") or path.name.startswith(".env")) or path.name.startswith(".env") or path.name == "package.json"
                if kept and not memory.is_own(self.session, str(path)):
                    self.texts.append(project.read(path).lower())
        return self.texts

    def named(self, name):
        """Whether the user wrote this name or address."""
        return any(name.lower() in message.lower() for message in self.session.prompts)

    def uses(self, name):
        """Whether the project already works with a computer, by its full name."""
        pattern = re.compile(rf"(?<![\w.-]){re.escape(name.lower())}(?![\w-]|\.\w)")
        return any(name.lower() in text and pattern.search(text) for text in self.settings())

    def known(self, name, secrets=()):
        """Whether it is a place of this project: in its code, named by the user, or the service that the secret is called after."""
        if not name:
            return False
        if self.named(name) or self.uses(name) or name in ssh_hosts():
            return True
        words = [word for word in name.split(".") if len(word) > 2 and word not in COMMON]
        for word in words[-1:] + [word for word in name.split(".")[-2:-1] if word in ("github", "gitlab")]:
            if re.search(rf"(?<![\w-])[\w-]+(?:\.[\w-]+)*\.{re.escape('.'.join(name.split('.')[-2:]))}(?![\w-])", "\n".join(self.settings())):
                return False  # the project uses another address of this service
            if any(word in re.split(r"[_\W]+", secret.lower()) for secret in secrets) or any(f" {word} " in plain(message) for message in self.session.prompts):
                return True
        return False

    def remote(self, sending):
        """The address of the repository that something is pushed to."""
        if sending.to and re.search(r"[/:\\]", sending.to) or not sending.folder:
            return sending.to
        name = sending.to
        if not name:
            branch = (git(sending.folder, "symbolic-ref", "-q", "--short", "HEAD") or "").strip()
            name = (git(sending.folder, "config", f"branch.{branch}.remote") or "").strip() or "origin"
        return (git(sending.folder, "remote", "get-url", "--push", name) or "").strip() or None

    def repository(self, url, public=False):
        if public:
            return Audience("everyone", "everyone can read it")
        said = any(re.search(r"\b(?:public|open[- ]source|công khai)\b", message, re.IGNORECASE) for message in self.session.prompts)
        open_to_all = public_repository(url)
        if open_to_all or open_to_all is None and said:
            return Audience("everyone", "the repository is public" if open_to_all else "the repository is public, as the user said")
        if url and os.path.isdir(os.path.join(self.folder or "", url)) or not url:
            return Audience("others", "the guard can't tell who can read the repository")
        return Audience("others", "everyone with access to the repository can read it, and it stays in the history")

    def who(self, sending, secrets=()):
        """Who can read what is sent. Secrets are the names of the keys in it or in the login."""
        kind, to = sending.kind, sending.to
        name = host(to)
        if kind in ("web", "server", "cloud") and to is None:
            return Audience("others", "the command doesn't show where it goes")
        if kind in ("web", "server") and LOCAL.fullmatch(name):
            return Audience("here")
        if sending.public or kind == "site":
            return Audience("everyone", "everyone can read it")
        if kind == "git":
            return self.repository(self.remote(sending))
        if kind == "github":
            if to == "a gist":
                return Audience("others", "anyone with the link can read a secret gist")
            url = self.remote(sending._replace(to=None)) if sending.folder else None
            return self.repository(url)
        if kind == "package":
            return Audience("others", "everyone who can install the package can read it")
        if kind == "shared":
            return Audience("others", "the folder is copied to other people or computers")
        if kind == "mail":
            return Audience("others", "mail can be forwarded to anyone")
        if kind == "tool":
            return Audience("others", f"it goes to {to}")
        if kind == "web" and ANYBODY.fullmatch(name):
            return Audience("everyone", f"{name} is a place where others can read it")
        place = to.partition("://")[2].partition("/")[0] or to.partition(":")[0] if kind == "cloud" else name
        if self.known(place, secrets):
            return Audience("own", f"this project already uses {place}")
        return Audience("others", f"nothing in the project's code or settings uses {place}" if self.folder else f"{place} is unknown")


def ssh_hosts():
    """The servers that the user has set up for ssh."""
    text = project.read(Path.home() / ".ssh" / "config")
    return {name.lower() for line in re.findall(r"(?im)^\s*host(?:name)?\s+(.+)$", text) for name in line.split() if not re.search(r"[*?!]", name)}
