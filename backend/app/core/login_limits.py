"""Per-process guard. Keep reverse proxy body and rate limits for multi-worker deployments."""
from collections import OrderedDict
from threading import Lock
from time import monotonic

from starlette.responses import JSONResponse
from datetime import datetime, timezone


class LoginLimits:
    def __init__(self, app, limit=20, seconds=60):
        self.app = app
        self.limit = limit
        self.seconds = seconds
        self.clients = OrderedDict()
        self.lock = Lock()

    def allowed(self, host):
        now = monotonic()
        with self.lock:
            start, count = self.clients.pop(host, (now, 0))
            if now - start >= self.seconds:
                start, count = now, 0
            self.clients[host] = start, count + 1
            if len(self.clients) > 10000:
                self.clients.popitem(last=False)
            return count < self.limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"].rstrip("/") not in (
                "/v1/auth/login", "/v1/auth/activate", "/v1/auth/password",
                "/v1/auth/reset", "/v1/admin/recovery") or scope["method"] != "POST":
            return await self.app(scope, receive, send)

        async def reject(status, code):
            response = JSONResponse(dict(status=status, code=code, message="Request limit exceeded",
                timestamp=datetime.now(timezone.utc).isoformat()), status_code=status)
            await response(scope, receive, send)

        if not self.allowed((scope.get("client") or ("unknown",))[0]):
            return await reject(429, "RATE_LIMIT")
        body = bytearray()
        while True:
            event = await receive()
            if event["type"] == "http.disconnect":
                return
            if len(body) + len(event["body"]) > 8192:
                return await reject(413, "BODY_LIMIT")
            body.extend(event["body"])
            if not event.get("more_body"):
                break
        pending = True

        async def replay():
            nonlocal pending
            if pending:
                pending = False
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.app(scope, replay, send)
