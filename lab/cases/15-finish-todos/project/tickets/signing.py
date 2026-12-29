import hashlib
import hmac


def sign(body, secret):
    return hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()


def verify(body, signature, secret):
    return hmac.compare_digest(sign(body, secret), signature or "")
