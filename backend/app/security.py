"""Protection for a public site: host and origin checks, sign-in, rate limits, body limits, headers."""
import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque
from http.cookies import CookieError, SimpleCookie
from threading import Lock
from urllib.parse import urlparse

from starlette.responses import JSONResponse

from . import config

COOKIE = "studio_session"
SESSION_SECONDS = 7 * 24 * 3600
_fallback_secret = secrets.token_hex(32)
_hits = defaultdict(deque)
_lock = Lock()


def allow(key, limit, window):
    """In-memory sliding window. Counts the attempt only when it is allowed."""
    now = time.monotonic()
    with _lock:
        if len(_hits) > 5000:
            for old in [k for k, v in _hits.items() if not v or now - v[-1] > 3600]:
                del _hits[old]
        queue = _hits[key]
        while queue and now - queue[0] > window:
            queue.popleft()
        if len(queue) >= limit:
            return False
        queue.append(now)
        return True


def password_ready():
    return len(config.get("APP_PASSWORD")) >= config.MIN_PASSWORD


def _sign(text):
    # The access code is part of the signature, so changing it signs everyone out
    key = (config.get("SECRET_KEY") or _fallback_secret) + config.get("APP_PASSWORD")
    return hmac.new(key.encode(), text.encode(), hashlib.sha256).hexdigest()


def new_session():
    body = f"{secrets.token_hex(16)}.{int(time.time()) + SESSION_SECONDS}"
    return f"{body}.{_sign(body)}"


def session_user(cookie_header):
    if not config.PUBLIC:
        return "local"
    if not password_ready():
        return None
    try:
        value = SimpleCookie(cookie_header)[COOKIE].value
        user, expires, signature = value.split(".")
        good = hmac.compare_digest(signature.encode(), _sign(f"{user}.{expires}").encode())
        return user if good and int(expires) > time.time() else None
    except (KeyError, ValueError, CookieError):
        return None


def password_matches(text):
    return password_ready() and hmac.compare_digest(text.encode(), config.get("APP_PASSWORD").encode())


HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'self'; img-src 'self' blob: data:; media-src 'self'; "
                               "style-src 'self' 'unsafe-inline'; script-src 'self'; object-src 'none'; "
                               "base-uri 'self'; form-action 'self'; frame-ancestors 'none'",
}
OPEN_API = ("/api/session", "/api/login", "/api/logout")


class Guard:
    """Runs before FastAPI, so unwanted requests are refused before their body is read.
    No CORS headers are sent: only this site's own pages can call the API."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "websocket":
            return await send({"type": "websocket.close", "code": 1008})
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path, method = scope["path"], scope["method"]
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        ip = (scope.get("client") or ("unknown",))[0]

        async def secure_send(message):
            if message["type"] == "http.response.start":
                extra = dict(HEADERS)
                if config.PUBLIC:
                    extra["Strict-Transport-Security"] = "max-age=31536000"
                if path.startswith("/api/"):
                    extra["Cache-Control"] = "private, no-store"
                message["headers"] = list(message.get("headers", [])) + [
                    (k.lower().encode(), v.encode()) for k, v in extra.items()]
            await send(message)

        async def refuse(status, detail):
            await JSONResponse({"detail": detail}, status_code=status)(scope, receive, secure_send)

        if path == "/healthz":
            return await self.app(scope, receive, secure_send)
        host = headers.get("host", "").lower()
        if host.rsplit(":", 1)[0] not in config.allowed_hosts():
            return await refuse(400, "This address is not allowed. Add it to ALLOWED_HOSTS.")
        origin = headers.get("origin")
        if method not in ("GET", "HEAD") and origin:
            parsed = urlparse(origin)
            if config.PUBLIC:
                same = parsed.scheme == "https" and parsed.netloc.lower() == host
            else:
                same = parsed.hostname in ("localhost", "127.0.0.1")
            if not same:
                return await refuse(403, "Request blocked.")
        if path.startswith("/api/"):
            if config.PUBLIC and not allow(("api", ip), 240, 60):
                return await refuse(429, "Too many requests. Wait a minute and try again.")
            if path not in OPEN_API and not session_user(headers.get("cookie", "")):
                return await refuse(401, "Enter the access code to continue.")

        if method in ("GET", "HEAD"):
            return await self.app(scope, receive, secure_send)
        # Count the real bytes received; a Content-Length header can be missing or false
        limit = config.MAX_UPLOAD_BYTES + 100_000 if path == "/api/jobs" else 4096
        body, more = bytearray(), True
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body += message.get("body", b"")
            more = message.get("more_body", False)
            if len(body) > limit:
                return await refuse(413, "The upload is too large. The limit is 10 MB.")
        sent = False

        async def replay():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay, secure_send)
