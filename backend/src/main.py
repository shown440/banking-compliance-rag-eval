"""Application factory and ASGI entry point.

Run with:
    uvicorn src.main:app --reload

Startup loads the embedding model and the cross-encoder once, in the
lifespan handler. Loading them per request would add seconds to every
call; loading them lazily on the first request would make one unlucky
user wait ninety seconds while the rest time out behind them.

মডেল একবারই startup-এ লোড হয়। প্রতি request-এ করলে প্রতিটা কলে কয়েক সেকেন্ড
যোগ হতো; প্রথম request-এ করলে একজন ব্যবহারকারী ৯০ সেকেন্ড অপেক্ষা করতেন।
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from src import __version__
from src.api.v1.router import api_router
from src.common.branding import api_description
from src.common.logging import configure_logging, get_logger
from src.common.tracing import configure_tracing
from src.config import get_settings
from src.database import check_database, dispose_engine
from src.exceptions import register_error_handlers
from src.llm.dependencies import registry
from src.middleware import (
    RateLimitMiddleware,
    RequestContextMiddleware,
    SecurityHeadersMiddleware,
)

log = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown.

    A failed database check logs an error but does NOT abort startup. The
    service can still serve ``/health`` and ``/branding``, and an
    orchestrator needs a container that reports "degraded" far more than
    it needs one that crash-loops with the reason only in a log it is
    rotating away.

    DB না পেলেও সার্ভিস চালু থাকে — তখন /health "degraded" বলে। crash-loop
    করলে কারণটাই দেখা যায় না।
    """
    settings = get_settings()
    configure_logging()
    # Installed before the first request is served, and only when the
    # operator asked for it. Returns whether it actually happened, which
    # is what /health reports — "enabled" in a setting and "exporting
    # spans" are not the same claim.
    configure_tracing(app, settings)

    log.info(
        "Starting %s v%s — env=%s, store=%s, generator=%s, judge=%s%s",
        settings.app_name,
        __version__,
        settings.app_env,
        settings.vector_store,
        settings.generator_spec.label,
        settings.judge_spec.label if settings.judge_enabled else "disabled",
        "" if settings.judge_is_independent else " (NOT independent of the generator)",
    )

    database_ok, detail = check_database()
    if database_ok:
        log.info("Database reachable")
    else:
        log.error("Database NOT reachable: %s", detail)

    try:
        registry.warm(settings)
    except Exception as exc:
        log.error("Model warm-up failed: %s", exc, exc_info=exc)

    if settings.synthetic_corpus_banner:
        log.warning(
            "SYNTHETIC_CORPUS_BANNER is on: the shipped corpus is fabricated "
            "demonstration text, not real regulation."
        )

    yield

    log.info("Shutting down")
    registry.cooldown()
    dispose_engine()


def create_app() -> FastAPI:
    """Build the application.

    A factory rather than a module-level instance, so tests can construct
    an app with overridden settings instead of being stuck with whatever
    the environment happened to hold at import time.
    """
    settings = get_settings()

    app = FastAPI(
        title=settings.app_long_name,
        description=api_description(settings),
        version=__version__,
        lifespan=lifespan,
        # Documentation is switchable, and the production config validator
        # refuses to boot with it enabled.
        docs_url="/docs" if settings.enable_api_docs else None,
        redoc_url="/redoc" if settings.enable_api_docs else None,
        openapi_url="/openapi.json" if settings.enable_api_docs else None,
        contact={"name": settings.author_name, "url": settings.author_github_url},
        license_info={"name": "MIT", "url": f"{settings.repo_url}/blob/main/LICENSE"},
    )

    # ── Middleware. Starlette applies these OUTERMOST-FIRST, which is the
    #    reverse of the order they are added. The context middleware is
    #    added last so it runs first and every later log line carries a
    #    correlation id.
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        # Credentials are required because the refresh token is a cookie.
        # This is exactly why the settings validator rejects a wildcard
        # origin: browsers forbid the combination, and the resulting
        # failure is silent and baffling.
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID", "X-Response-Time-Ms"],
        max_age=600,
    )
    app.add_middleware(RequestContextMiddleware)

    register_error_handlers(app)
    app.include_router(api_router, prefix=settings.api_v1_prefix)

    @app.get("/", include_in_schema=False)
    def root() -> dict:
        """Points a browser at something useful instead of a 404."""
        return {
            "name": settings.app_long_name,
            "version": __version__,
            "tagline": settings.app_tagline,
            "docs": "/docs" if settings.enable_api_docs else None,
            "health": f"{settings.api_v1_prefix}/health",
            "repository": settings.repo_url,
        }

    return app


app = create_app()
