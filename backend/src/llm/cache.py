"""Answer cache, with graceful degradation.

The cache key is ``(question, retrieval fingerprint, generator label)``.
Including the fingerprint is the important part and not merely tidy:
change any retrieval setting — chunk size, rerank on/off, top-k — and
every cached answer becomes unreachable automatically. The system can
therefore never show an answer that was produced by a configuration the
operator has since edited, which in a compliance tool would be a quiet
correctness failure rather than a stale-cache annoyance.

cache key-এর মধ্যে config-এর hash আছে। তাই কোনো সেটিং বদলালেই পুরোনো
ক্যাশ অকেজো হয়ে যায় — বদলানো কনফিগের পুরোনো উত্তর কখনো দেখানো হবে না।

Redis is optional. With ``REDIS_ENABLED=false``, or when Redis is simply
unreachable, this falls back to a bounded in-process dictionary so that
``git clone && make dev`` works for someone who only wants to read the
code. A cache that can break the application is a liability.
"""

from __future__ import annotations

import json
from collections import OrderedDict
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from src.common.hashing import cache_key
from src.common.logging import get_logger
from src.config import Settings, get_settings

#: Any response model an entry can be read back as.
ModelT = TypeVar("ModelT", bound=BaseModel)

log = get_logger(__name__)


class _BoundedMemoryCache:
    """LRU dictionary, used when Redis is absent.

    Bounded because an unbounded process-local cache on a long-running API
    is a memory leak with a friendly name.
    """

    def __init__(self, max_entries: int = 512) -> None:
        self._store: OrderedDict[str, str] = OrderedDict()
        self._max = max_entries

    def get(self, key: str) -> str | None:
        if key not in self._store:
            return None
        self._store.move_to_end(key)
        return self._store[key]

    def set(self, key: str, value: str) -> None:
        self._store[key] = value
        self._store.move_to_end(key)
        while len(self._store) > self._max:
            self._store.popitem(last=False)

    def delete_prefix(self, prefix: str) -> int:
        doomed = [k for k in self._store if k.startswith(prefix)]
        for key in doomed:
            del self._store[key]
        return len(doomed)

    def clear(self) -> None:
        self._store.clear()

    def __len__(self) -> int:
        return len(self._store)


class AnswerCache:
    """Caches generated answers, keyed by question and configuration."""

    _PREFIX = "clauselens:answer:"

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._redis: Any = None
        self._fallback = _BoundedMemoryCache()
        self._hits = 0
        self._misses = 0

        if self.settings.redis_enabled:
            self._connect()

    def _connect(self) -> None:
        try:
            import redis

            client = redis.Redis.from_url(
                self.settings.redis_url, decode_responses=True, socket_timeout=2
            )
            client.ping()
            self._redis = client
            log.info(
                "Answer cache: Redis at %s:%s", self.settings.redis_host, self.settings.redis_port
            )
        except Exception as exc:
            log.warning(
                "Redis unavailable (%s) — falling back to an in-process cache. "
                "Set REDIS_ENABLED=false to silence this.",
                type(exc).__name__,
            )
            self._redis = None

    @property
    def backend(self) -> str:
        return "redis" if self._redis is not None else "memory"

    def is_reachable(self) -> bool | None:
        """For ``/health``. ``None`` when Redis is deliberately disabled."""
        if not self.settings.redis_enabled:
            return None
        if self._redis is None:
            return False
        try:
            return bool(self._redis.ping())
        except Exception:
            return False

    # ── Keys ─────────────────────────────────────────────────────────

    def build_key(self, question: str, fingerprint: dict[str, Any], generator: str) -> str:
        """Normalised, configuration-scoped cache key.

        The question is lower-cased and whitespace-collapsed, so trivially
        different phrasings of the same string share an entry. Nothing
        semantic is attempted — "what is the CTR threshold" and "cash
        reporting limit?" are different questions and must stay so.
        """
        normalised = " ".join(question.lower().split())
        return self._PREFIX + cache_key(normalised, fingerprint, generator)

    # ── Operations ───────────────────────────────────────────────────

    def get(self, key: str) -> dict[str, Any] | None:
        raw: str | None
        try:
            raw = self._redis.get(key) if self._redis is not None else self._fallback.get(key)
        except Exception as exc:
            log.warning("Cache read failed (%s) — treating as a miss", type(exc).__name__)
            return None

        if raw is None:
            self._misses += 1
            return None

        try:
            self._hits += 1
            return json.loads(raw)
        except json.JSONDecodeError:
            # A corrupt entry is discarded rather than served.
            log.warning("Discarding corrupt cache entry")
            return None

    def get_model(self, key: str, model: type[ModelT]) -> ModelT | None:
        """Read an entry back as a validated model, or miss.

        An entry written by an older build can disagree with today's
        schema. Validating here — instead of at each call site — means one
        stale entry is dropped and the question is answered afresh, rather
        than raising a 500 that only ever appears on the *second* identical
        question. The entry is deleted so the next request is a clean miss.

        পুরোনো build-এর লেখা entry আজকের schema-র সাথে না মিললে সেটা বাদ
        দিয়ে নতুন করে উত্তর তৈরি হয় — 500 দেওয়া হয় না।
        """
        payload = self.get(key)
        if payload is None:
            return None
        try:
            return model.model_validate(payload)
        except ValidationError:
            log.warning(
                "Discarding a cached entry that no longer validates as %s",
                model.__name__,
            )
            self.invalidate(key)
            return None

    def invalidate(self, key: str) -> None:
        """Delete one entry. Used when an entry is found unusable."""
        try:
            if self._redis is not None:
                self._redis.delete(key)
            else:
                self._fallback.delete_prefix(key)
        except Exception as exc:
            log.warning("Cache delete failed (%s) — continuing", type(exc).__name__)

    def set(self, key: str, value: dict[str, Any]) -> None:
        try:
            payload = json.dumps(value, default=str)
        except (TypeError, ValueError) as exc:
            log.warning("Answer not cacheable: %s", exc)
            return

        try:
            if self._redis is not None:
                self._redis.setex(key, self.settings.answer_cache_ttl_seconds, payload)
            else:
                self._fallback.set(key, payload)
        except Exception as exc:
            log.warning("Cache write failed (%s) — continuing", type(exc).__name__)

    def invalidate_all(self) -> int:
        """Drop every cached answer. Called after an ingestion.

        Required, not optional: a new corpus means the previous answers
        were produced against different evidence. Serving them afterwards
        would cite passages that may no longer exist.

        ingest-এর পর ক্যাশ মুছে ফেলা বাধ্যতামূলক — নতুন corpus মানে পুরোনো
        উত্তরের প্রমাণই আর নেই।
        """
        try:
            if self._redis is not None:
                removed = 0
                # SCAN, not KEYS: KEYS blocks the Redis event loop for the
                # duration of a full keyspace sweep.
                for key in self._redis.scan_iter(match=f"{self._PREFIX}*", count=200):
                    self._redis.delete(key)
                    removed += 1
                log.info("Invalidated %d cached answers", removed)
                return removed
            removed = self._fallback.delete_prefix(self._PREFIX)
            log.info("Invalidated %d cached answers (in-process)", removed)
            return removed
        except Exception as exc:
            log.warning("Cache invalidation failed: %s", exc)
            return 0

    def stats(self) -> dict[str, Any]:
        total = self._hits + self._misses
        return {
            "backend": self.backend,
            "hits": self._hits,
            "misses": self._misses,
            "hit_rate": round(self._hits / total, 4) if total else 0.0,
            "ttl_seconds": self.settings.answer_cache_ttl_seconds,
        }


_cache: AnswerCache | None = None


def get_answer_cache() -> AnswerCache:
    """Process-wide cache instance."""
    global _cache
    if _cache is None:
        _cache = AnswerCache()
    return _cache


def reset_answer_cache() -> None:
    """Drop the singleton. Tests only."""
    global _cache
    _cache = None
