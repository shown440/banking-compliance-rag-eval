"""The limiter as a client sees it: status, envelope and Retry-After.

A limiter that counts correctly but answers with the wrong shape is still
a broken API. These assert the wire contract — 429, the project's uniform
error envelope, a parseable ``Retry-After`` — without a database or a
model, by mounting one tiny route behind the real middleware.

ক্লায়েন্ট যা দেখে সেটাই এখানে পরীক্ষা হচ্ছে: 429, একই error envelope, আর
পড়া যায় এমন Retry-After হেডার।
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.middleware import RateLimitMiddleware


@pytest.fixture
def limited_client(monkeypatch):
    """One route, the real middleware, a two-per-minute default limit."""
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("RATE_LIMIT_DEFAULT_PER_MINUTE", "2")
    # Force the in-process backend: these tests are about the HTTP
    # contract, not about where the counter lives.
    monkeypatch.setenv("REDIS_ENABLED", "false")

    from src.config import get_settings

    get_settings.cache_clear()

    app = FastAPI()
    app.add_middleware(RateLimitMiddleware)

    @app.get("/v1/things")
    def read_things() -> dict[str, bool]:
        return {"ok": True}

    @app.get("/health")
    def health() -> dict[str, bool]:
        return {"ok": True}

    with TestClient(app) as client:
        yield client


def test_admits_up_to_the_limit(limited_client):
    assert limited_client.get("/v1/things").status_code == 200
    assert limited_client.get("/v1/things").status_code == 200


def test_rejects_with_429_and_the_uniform_envelope(limited_client):
    limited_client.get("/v1/things")
    limited_client.get("/v1/things")
    response = limited_client.get("/v1/things")

    assert response.status_code == 429
    body = response.json()
    # The same envelope every other error uses: a stable machine-readable
    # code, a human message, and the correlation id.
    assert body["code"] == "rate_limited"
    assert "Rate limit exceeded" in body["message"]
    assert body["details"]["retry_after_seconds"] >= 1
    assert "request_id" in body


def test_sends_a_retry_after_header_a_client_can_act_on(limited_client):
    limited_client.get("/v1/things")
    limited_client.get("/v1/things")
    response = limited_client.get("/v1/things")

    retry_after = response.headers.get("Retry-After")
    assert retry_after is not None
    assert int(retry_after) >= 1


def test_health_is_never_limited(limited_client):
    """A limited health probe takes the service out of rotation.

    An orchestrator polls /health more often than anything else, so
    counting those requests would eventually fail the probe and restart a
    perfectly healthy container.
    """
    for _ in range(10):
        assert limited_client.get("/health").status_code == 200


def test_preflight_is_never_limited(limited_client):
    """A browser sends OPTIONS before each cross-origin call.

    Counting preflights would halve every limit for browser clients and
    for nobody else.
    """
    for _ in range(10):
        assert limited_client.options("/v1/things").status_code != 429


def test_disabled_means_disabled(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "false")
    monkeypatch.setenv("RATE_LIMIT_DEFAULT_PER_MINUTE", "1")
    monkeypatch.setenv("REDIS_ENABLED", "false")

    from src.config import get_settings

    get_settings.cache_clear()

    app = FastAPI()
    app.add_middleware(RateLimitMiddleware)

    @app.get("/v1/things")
    def read_things() -> dict[str, bool]:
        return {"ok": True}

    with TestClient(app) as client:
        for _ in range(5):
            assert client.get("/v1/things").status_code == 200
