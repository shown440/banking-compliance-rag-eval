"""Sliding-window rate limiting, shared across replicas when Redis is up.

এক replica হলে in-process counter-ই যথেষ্ট। একাধিক replica হলে প্রতিটার
নিজস্ব counter মানে আসল সীমা = configured × replica সংখ্যা — তাই Redis-এ
একটাই counter রাখা হয়।

Two backends behind one interface:

``RedisWindow``
    One counter per key in a Redis sorted set, shared by every replica.
    This is the correct answer whenever more than one process serves
    traffic: with per-process counters the effective limit is the
    configured value multiplied by the replica count, which is not a
    limit anyone chose.

``InProcessWindow``
    A deque per key in local memory. Correct for exactly one process, and
    used when Redis is disabled or unreachable.

The fallback is deliberate and it is **fail-open on availability,
fail-closed on nothing**: if Redis disappears mid-flight the limiter
degrades to per-process counting rather than rejecting every request. For
this application that is the right trade — the limiter protects an
expensive inference path from accidental hammering, it is not an
authorization control, and refusing all traffic because a cache is down
would turn a soft dependency into a hard one. The authorization controls
are in ``src.auth`` and they do not consult Redis.

The window is **sliding**, not fixed: a fixed window lets twice the limit
through across a boundary (all of it at 0:59, all of it again at 1:01),
which is the failure mode people discover in production.
"""

from __future__ import annotations

import time
from collections import deque
from typing import Any, Protocol

from src.common.logging import get_logger
from src.config import Settings, get_settings

log = get_logger(__name__)

#: Trim, count, admit and expire in one round trip, so two replicas
#: cannot both observe "limit-1 hits" and both admit a request. The whole
#: point of moving the counter to Redis is lost without atomicity, and a
#: read-then-write pipeline is not atomic across clients.
#:
#: KEYS[1] = the counter key
#: ARGV[1] = now (unix seconds, float)   ARGV[2] = window seconds
#: ARGV[3] = limit                        ARGV[4] = a unique member id
#: Returns {allowed (0|1), retry_after_seconds}
_SLIDING_WINDOW_LUA = """
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local member = ARGV[4]

redis.call('ZREMRANGEBYSCORE', KEYS[1], 0, now - window)
local used = redis.call('ZCARD', KEYS[1])

if used >= limit then
  local oldest = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')
  local retry = window
  if oldest[2] then
    retry = window - (now - tonumber(oldest[2]))
  end
  if retry < 1 then retry = 1 end
  return {0, math.ceil(retry)}
end

redis.call('ZADD', KEYS[1], now, member)
redis.call('EXPIRE', KEYS[1], math.ceil(window))
return {1, 0}
"""


class RateLimiter(Protocol):
    """One call per request: record a hit and say whether it is allowed."""

    @property
    def backend(self) -> str:
        """``"redis"`` or ``"memory"`` — surfaced on ``/health``."""

    def hit(self, key: str, limit: int, window: int) -> tuple[bool, int]:
        """Return ``(allowed, retry_after_seconds)``."""


class InProcessWindow:
    """Per-process sliding window. Correct for a single process only."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = {}

    @property
    def backend(self) -> str:
        return "memory"

    def hit(self, key: str, limit: int, window: int) -> tuple[bool, int]:
        now_ts = time.monotonic()
        bucket = self._hits.setdefault(key, deque())
        while bucket and now_ts - bucket[0] > window:
            bucket.popleft()

        if len(bucket) >= limit:
            return False, int(window - (now_ts - bucket[0])) + 1

        bucket.append(now_ts)
        return True, 0


class RedisWindow:
    """Sliding window shared by every replica, in one Redis sorted set."""

    def __init__(self, client: Any, *, fallback: InProcessWindow) -> None:
        self._client = client
        self._fallback = fallback
        self._script = client.register_script(_SLIDING_WINDOW_LUA)
        self._degraded = False

    @property
    def backend(self) -> str:
        return "memory" if self._degraded else "redis"

    def hit(self, key: str, limit: int, window: int) -> tuple[bool, int]:
        member = f"{time.time_ns()}"
        try:
            allowed, retry_after = self._script(
                keys=[f"ratelimit:{key}"],
                args=[time.time(), window, limit, member],
            )
        except Exception as exc:  # redis down, timeout, script error
            # Degrade to per-process counting rather than rejecting
            # traffic. Logged once at WARNING, then at DEBUG, so an outage
            # does not produce one log line per request.
            if not self._degraded:
                log.warning(
                    "Rate limiter: Redis unavailable (%s) — falling back to "
                    "per-process counting. With several replicas the "
                    "effective limit is now the configured value times the "
                    "replica count.",
                    exc,
                )
                self._degraded = True
            return self._fallback.hit(key, limit, window)

        if self._degraded:
            log.info("Rate limiter: Redis is back — counters are shared again.")
            self._degraded = False
        return bool(allowed), int(retry_after)


def make_rate_limiter(settings: Settings) -> RateLimiter:
    """Build the sharpest limiter the environment actually supports.

    Called once, at application start. A connection failure here is not
    fatal: the in-process limiter is a correct limiter for one process,
    and this application is deployed as one container by default.
    """
    fallback = InProcessWindow()
    if not settings.redis_enabled:
        log.info("Rate limiter: in-process (REDIS_ENABLED=false)")
        return fallback

    try:
        import redis

        client = redis.Redis.from_url(
            settings.redis_rate_limit_url,
            decode_responses=True,
            socket_timeout=2,
        )
        client.ping()
    except Exception as exc:
        log.warning(
            "Rate limiter: Redis unreachable at %s:%s (%s) — using per-process "
            "counters. Correct for one replica, NOT for several.",
            settings.redis_host,
            settings.redis_port,
            exc,
        )
        return fallback

    log.info(
        "Rate limiter: Redis at %s:%s db %s — counters shared across replicas",
        settings.redis_host,
        settings.redis_port,
        settings.redis_db_rate_limit,
    )
    return RedisWindow(client, fallback=fallback)


#: One limiter per process. Built on first use and reused, because the
#: Redis connection and the registered Lua script should not be recreated
#: per request — and because ``/health`` has to report the same backend
#: the middleware is actually using, not a second one it built itself.
#:
#: একটাই limiter — middleware আর /health দুজনেই একই জিনিস দেখে।
_limiter: RateLimiter | None = None


def get_rate_limiter() -> RateLimiter:
    """The process-wide limiter, built once."""
    global _limiter
    if _limiter is None:
        _limiter = make_rate_limiter(get_settings())
    return _limiter


def reset_rate_limiter() -> None:
    """Drop the cached limiter. For tests that change configuration."""
    global _limiter
    _limiter = None
