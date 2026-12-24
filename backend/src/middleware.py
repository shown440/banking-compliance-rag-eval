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

from src.common import metrics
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
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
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
            # The same timing, recorded once more as a metric. It is
            # measured here rather than in a second middleware because a
            # separate timing middleware would measure a different
            # interval — whatever sits between the two — and the two
            # numbers would then disagree for no visible reason.
            #
            # একই সময় metric হিসেবেও রাখা হয়; আলাদা middleware বসালে দুটো
            # সংখ্যা আলাদা হয়ে যেত, কারণ মাপার সীমা এক হতো না।
            self._record(request, status_code, duration_ms / 1000)
            request_id_var.reset(token)
            actor_var.reset(actor_token)

        response.headers["X-Request-ID"] = correlation_id
        response.headers["X-Response-Time-Ms"] = f"{duration_ms:.0f}"
        return response

    @staticmethod
    def _record(request: Request, status_code: int, duration_s: float) -> None:
        """Record one request against the HTTP series.

        The label is the matched **route template**, never the raw path:
        `/corpus/documents/{doc_id}` is one series for every document,
        while the raw path would create a new, permanently retained time
        series per document id — and per 404 a scanner invents.

        A request that matched no route is labelled ``unmatched`` for the
        same reason. The route is read from the request scope, which
        Starlette populates during routing, so it is available here only
        because this middleware wraps the router rather than preceding
        it.
        """
        settings = get_settings()
        if not settings.metrics_enabled:
            return

        route = request.scope.get("route")
        template = getattr(route, "path", None) or "unmatched"
        # Routers are mounted under a prefix, and the route object carries
        # its path relative to the router it was declared on — `/health`,
        # not `/api/v1/health`. The label has to be the path a reader sees
        # in a dashboard and writes in METRICS_EXCLUDE_PATHS, so the
        # prefix is restored here rather than requiring every operator to
        # know which half of the path the framework keeps.
        #
        # route.path হয় router-সাপেক্ষ (`/health`), পুরো পথ নয় — তাই prefix
        # এখানে জুড়ে দেওয়া হয়, যাতে dashboard আর .env একই নাম দেখে।
        if template != "unmatched" and not template.startswith(settings.api_v1_prefix):
            template = f"{settings.api_v1_prefix}{template}"
        if template in settings.metrics_excluded_paths:
            return

        metrics.http_requests_total.labels(
            method=request.method,
            route=template,
            status=metrics.status_class(status_code),
        ).inc()
        metrics.http_request_duration_seconds.labels(
            method=request.method,
            route=template,
        ).observe(duration_s)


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
