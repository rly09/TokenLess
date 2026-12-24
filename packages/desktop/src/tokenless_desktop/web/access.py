"""Only the window of this session may talk to the service (SECURITY_PRIVACY.md, section 4)."""

from __future__ import annotations

import hmac
import secrets
from http.cookies import CookieError, SimpleCookie
from urllib.parse import parse_qs

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse, RedirectResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from tokenless_core.integration import log_event

HOST = "127.0.0.1"
_POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
    "connect-src 'self'; font-src 'self'; form-action 'none'; base-uri 'none'; "
    "frame-ancestors 'none'"
)
_HEADERS = {
    "content-security-policy": _POLICY,  # the interface cannot load or send anything elsewhere
    "x-content-type-options": "nosniff",
    "referrer-policy": "no-referrer",
    "cross-origin-resource-policy": "same-origin",
    "cache-control": "no-store",  # no page of a document in the disk cache of a browser
}


class SessionGuard:
    """Checks the address, the origin and a secret that only the window knows.

    The window opens `/start?key=...` once and gets the secret as a cookie. A cookie is sent to
    every port of a host, so its name has the port, and the origin is checked as well.
    """

    def __init__(self, app: ASGIApp, port: int, key: str | None = None) -> None:
        self._app = app
        self.key = key or secrets.token_urlsafe(32)
        self._host = f"{HOST}:{port}"
        self._cookie = f"tokenless_{port}"

    @property
    def start_url(self) -> str:
        return f"http://{self._host}/start?key={self.key}"

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return

        async def guarded_send(message: Message) -> None:
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message).update(_HEADERS)
            await send(message)

        headers = Headers(scope=scope)
        if headers.get("host") != self._host:  # another name that leads here: DNS rebinding
            await _refuse()(scope, receive, guarded_send)
        elif scope["path"] == "/start" and scope["method"] == "GET":
            given = parse_qs(scope["query_string"].decode("latin-1")).get("key", [""])[0]
            response = RedirectResponse("/", 303) if self._is_key(given) else _refuse()
            if self._is_key(given):
                response.set_cookie(self._cookie, self.key, httponly=True, samesite="strict")
            await response(scope, receive, guarded_send)
        elif not self._is_own_origin(headers) or not self._is_key(self._cookie_value(headers)):
            await _refuse()(scope, receive, guarded_send)
        else:
            await self._run(scope, receive, guarded_send)

    async def _run(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Starlette replies to an unexpected error and raises it again. The server would log it
        with its text, which can hold document content. The handler in `api.py` logs its type."""
        try:
            await self._app(scope, receive, send)
        except Exception as error:
            log_event("request_ended_early", code=type(error).__name__)

    def _is_key(self, value: str) -> bool:
        return hmac.compare_digest(value.encode(), self.key.encode())

    def _is_own_origin(self, headers: Headers) -> bool:
        origin = headers.get("origin")
        site = headers.get("sec-fetch-site", "none")
        return origin in (None, f"http://{self._host}") and site in ("none", "same-origin")

    def _cookie_value(self, headers: Headers) -> str:
        try:
            found = SimpleCookie(headers.get("cookie", "")).get(self._cookie)
        except CookieError:
            return ""
        return found.value if found else ""


def _refuse() -> JSONResponse:
    message = "Open TokenLess from its own window."
    return JSONResponse({"error": {"code": "FORBIDDEN", "message": message}}, 403)
