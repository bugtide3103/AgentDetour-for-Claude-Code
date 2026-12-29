import hmac
import secrets
import time
from http.cookies import SimpleCookie

from . import config

_sessions = {}


def log_in(password):
    """Returns a cookie, or None if the password is wrong."""
    if not config.ADMIN_PASSWORD or not hmac.compare_digest(password, config.ADMIN_PASSWORD):
        return None
    token = secrets.token_urlsafe(24)
    _sessions[token] = time.time() + config.SESSION_MINUTES * 60
    return f"session={token}; HttpOnly; Secure; SameSite=Strict; Max-Age={config.SESSION_MINUTES * 60}"


def valid(cookie_header):
    cookie = SimpleCookie(cookie_header or "").get("session")
    return bool(cookie) and _sessions.get(cookie.value, 0) > time.time()
