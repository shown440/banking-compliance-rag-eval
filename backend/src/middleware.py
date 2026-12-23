"""Middleware: correlation ids, timing, security headers, rate limiting.

Order matters and is set in the application factory. Starlette applies
middleware outermost-first, so the correlation id must be installed before
anything that logs — otherwise the first log lines of a request carry no
id and are impossible to correlate.

middleware-এর ক্রম গুরুত্বপূর্ণ: correlation id সবার আগে বসাতে হয়, নইলে
request-এর প্রথম লগ লাইনগুলোতে কোনো id থাকে না।
"""

from __future__ import annotations

import time
import uuid
from collections.abc import Awaitable, Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from src.common.logging import actor_var, get_logger, request_id_var
from src.common.rate_limit import get_rate_limiter
from src.config import get_settings

log = get_logger(__name__)

Handler = Callable[[Request], Awaitable[Response]]


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Assigns a correlation id and records request timing."""

    async def dispatch(self, request: Request, call_next: Handler) -> Response:
        # Honour an inbound id so a trace spans the proxy and the browser;
        # generate one otherwise. Truncated, because an unbounded header
        # value should not end up in every log line.
        incoming = request.headers.get("x-request-id", "")[:64]
        correlation_id = incoming or uuid.uuid4().hex[:16]
        token = request_id_var.set(correlation_id)
        actor_token = actor_var.set("-")

        started = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            duration_ms = (time.perf_counter() - started) * 1000
            # Health checks run every fifteen seconds; logging them at
            # info would bury everything else.
            if not request.url.path.endswith("/health"):
                log.info(
                    "%s %s → %.0f ms",
                    request.method,
                    request.url.path,
                    duration_ms,
                )
            request_id_var.reset(token)
            actor_var.reset(actor_token)

        response.headers["X-Request-ID"] = correlation_id
        response.headers["X-Response-Time-Ms"] = f"{duration_ms:.0f}"
        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Conservative security headers on every response.

    These are cheap and uncontroversial. The CSP is deliberately strict
    for the API: it serves JSON, so it needs no script, style or frame
    permissions at all, and a strict policy on a JSON endpoint costs
    nothing while closing off a class of content-sniffing attacks.
    """

    async def dispatch(self, request: Request, call_next: Handler) -> Response:
        response = await call_next(request)
        headers = {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
            "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
        }
        # /docs needs to load its own CSS and JS from a CDN, so the strict
        # API policy is not applied there.
        is_docs = request.url.path in {"/docs", "/redoc", "/openapi.json"}
        if not is_docs:
            headers["Content-Security-Policy"] = (
                "default-src 'none'; frame-ancestors 'none'; base-uri 'none'"
            )
        if get_settings().cookie_secure:
            headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        for name, value in headers.items():
            response.headers.setdefault(name, value)
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Sliding-window rate limiting, shared across replicas via Redis.

    The counting itself lives in :mod:`src.common.rate_limit`, which
    chooses a Redis-backed window when Redis is reachable and a
    per-process window otherwise. This class owns only the policy: which
    path gets which limit, who the request is attributed to, and what a
    rejection looks like on the wire.

    That split is the point. Counting and policy change for different
    reasons — a new endpoint changes the rules, a new deployment topology
    changes the backend — and keeping them in one class is what made the
    per-process limitation hard to fix the first time.

    গোনার কাজ ``src.common.rate_limit``-এ, আর কোন path-এ কত — সেই নীতি
    এখানে। দুটো আলাদা কারণে বদলায়, তাই আলাদা রাখা।
    """

    #: Path suffix → (requests, window seconds). The most specific match
    #: wins, so /ask is limited more tightly than a generic read.
    def __init__(self, app) -> None:
        super().__init__(app)
        settings = get_settings()
        self._enabled = settings.rate_limit_enabled
        self._rules: list[tuple[str, int, int]] = [
            ("/auth/login", settings.rate_limit_login_per_minute, 60),
            ("/corpus/ingest", settings.rate_limit_ingest_per_minute, 60),
            ("/ask", settings.rate_limit_ask_per_minute, 60),
            ("/evaluation/run", settings.rate_limit_eval_per_hour, 3600),
            ("/ablation/run", settings.rate_limit_eval_per_hour, 3600),
        ]
        self._default = (settings.rate_limit_default_per_minute, 60)
        self._limiter = get_rate_limiter()

    @property
    def backend(self) -> str:
        """Which counter store is in use, for ``/health``."""
        return self._limiter.backend

    def _rule_for(self, path: str) -> tuple[int, int]:
        for suffix, limit, window in self._rules:
            if path.endswith(suffix):
                return limit, window
        return self._default

    async def dispatch(self, request: Request, call_next: Handler) -> Response:
        if not self._enabled or request.method == "OPTIONS":
            return await call_next(request)

        path = request.url.path
        if path.endswith(("/health", "/branding")) or path in {"/docs", "/openapi.json"}:
            return await call_next(request)

        limit, window = self._rule_for(path)
        # Keyed by the bearer token when present, by address otherwise.
        # Using the token means a shared office address does not make one
        # user's activity consume everyone else's allowance.
        authorization = request.headers.get("authorization", "")
        subject = (
            authorization[-32:]
            if authorization
            else (request.client.host if request.client else "anonymous")
        )
        # The window and limit are part of the key, so editing a limit
        # starts a fresh window instead of inheriting counts recorded
        # under the old rule.
        key = f"{subject}:{limit}:{window}:{path}"

        allowed, retry_after = self._limiter.hit(key, limit, window)
        if not allowed:
            log.warning(
                "Rate limit hit on %s (%d/%ds, backend=%s)",
                path,
                limit,
                window,
                self._limiter.backend,
            )
            return JSONResponse(
                status_code=429,
                content={
                    "code": "rate_limited",
                    "message": (
                        f"Rate limit exceeded: {limit} request(s) per {window}s "
                        f"for this endpoint. Retry in {retry_after}s."
                    ),
                    "details": {"retry_after_seconds": retry_after},
                    "request_id": request_id_var.get(),
                },
                headers={"Retry-After": str(retry_after)},
            )

        return await call_next(request)
