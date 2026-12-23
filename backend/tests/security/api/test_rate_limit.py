"""The rate limiter: both backends, and the behaviour that motivated it.

The gap this closes (G5) was that counters were per process, so N
replicas meant N times the configured limit. The test that matters is
therefore not "does one limiter count" but "do two limiters sharing a
store count together".

যে ফাঁকটা বন্ধ হচ্ছে: আগে প্রতিটা process আলাদা গুনত, তাই N replica মানে
N গুণ সীমা। তাই আসল পরীক্ষা — একই store ভাগ করা দুটো limiter কি একসাথে
গোনে?

No Redis is required: a small fake implements the handful of commands the
Lua script uses, which keeps the test free, fast and deterministic. The
script itself is exercised against a real Redis in the integration suite.
"""

from __future__ import annotations

import math
import time

import pytest

from src.common.rate_limit import InProcessWindow, RedisWindow, make_rate_limiter
from src.config import Settings


class FakeRedis:
    """Just enough Redis to run the sliding-window script.

    Implements the script's semantics directly rather than interpreting
    Lua: the behaviour under test is the WINDOW, and a second
    implementation of the same algorithm is how a transcription error in
    either one gets caught.
    """

    def __init__(self) -> None:
        self.sets: dict[str, list[tuple[float, str]]] = {}
        self.calls = 0

    def register_script(self, _source: str):
        def run(keys: list[str], args: list[object]):
            self.calls += 1
            key = keys[0]
            now = float(args[0])  # type: ignore[arg-type]
            window = float(args[1])  # type: ignore[arg-type]
            limit = int(args[2])  # type: ignore[arg-type]
            member = str(args[3])

            entries = [e for e in self.sets.get(key, []) if e[0] > now - window]
            self.sets[key] = entries

            if len(entries) >= limit:
                oldest = min(e[0] for e in entries)
                retry = max(1.0, window - (now - oldest))
                return [0, math.ceil(retry)]

            entries.append((now, member))
            return [1, 0]

        return run


class BrokenRedis(FakeRedis):
    """A Redis that fails every call, to exercise the degraded path."""

    def register_script(self, _source: str):
        def run(**_kwargs):
            raise ConnectionError("redis is gone")

        return run


class TestInProcessWindow:
    def test_admits_up_to_the_limit_then_rejects(self):
        window = InProcessWindow()
        for _ in range(3):
            allowed, retry = window.hit("k", limit=3, window=60)
            assert allowed is True
            assert retry == 0

        allowed, retry = window.hit("k", limit=3, window=60)
        assert allowed is False
        assert 0 < retry <= 61

    def test_keys_are_counted_independently(self):
        window = InProcessWindow()
        assert window.hit("a", 1, 60)[0] is True
        assert window.hit("a", 1, 60)[0] is False
        # A different subject must not inherit the first one's exhaustion.
        assert window.hit("b", 1, 60)[0] is True

    def test_window_slides_rather_than_resetting_on_a_boundary(self):
        """A fixed window admits 2x the limit across its boundary.

        The classic failure: all N requests at 0:59 and all N again at
        1:01 is 2N in two seconds. A sliding window cannot do that, and
        this is the assertion that keeps it sliding.
        """
        window = InProcessWindow()
        assert window.hit("k", 2, 1)[0] is True
        assert window.hit("k", 2, 1)[0] is True
        assert window.hit("k", 2, 1)[0] is False

        time.sleep(1.1)
        # The two early hits have aged out of the window, not been reset
        # by a clock boundary.
        assert window.hit("k", 2, 1)[0] is True

    def test_reports_its_backend(self):
        assert InProcessWindow().backend == "memory"


class TestRedisWindow:
    def test_two_limiters_sharing_redis_count_together(self):
        """This is G5. Two replicas, one shared allowance.

        With per-process counters each limiter would admit the full limit
        and the effective limit would be double.
        """
        store = FakeRedis()
        replica_one = RedisWindow(store, fallback=InProcessWindow())
        replica_two = RedisWindow(store, fallback=InProcessWindow())

        assert replica_one.hit("user:ask", 2, 60)[0] is True
        assert replica_two.hit("user:ask", 2, 60)[0] is True
        # The third request is the third across BOTH replicas.
        assert replica_one.hit("user:ask", 2, 60)[0] is False
        assert replica_two.hit("user:ask", 2, 60)[0] is False

    def test_returns_a_usable_retry_after(self):
        store = FakeRedis()
        limiter = RedisWindow(store, fallback=InProcessWindow())
        limiter.hit("k", 1, 30)
        allowed, retry = limiter.hit("k", 1, 30)
        assert allowed is False
        # Retry-After must be a positive whole number of seconds, or the
        # header is useless to a client.
        assert isinstance(retry, int)
        assert 1 <= retry <= 30

    def test_reports_redis_as_its_backend(self):
        assert RedisWindow(FakeRedis(), fallback=InProcessWindow()).backend == "redis"

    def test_degrades_to_the_local_window_when_redis_fails(self):
        """Fail open on availability: an outage must not reject traffic.

        The limiter protects an expensive inference path; it is not an
        authorization control. Refusing every request because a cache is
        down would make a soft dependency hard.
        """
        fallback = InProcessWindow()
        limiter = RedisWindow(BrokenRedis(), fallback=fallback)

        allowed, _ = limiter.hit("k", 2, 60)
        assert allowed is True
        # And it says so, rather than claiming a shared counter it no
        # longer has.
        assert limiter.backend == "memory"

        # Still counting, just per process.
        assert limiter.hit("k", 2, 60)[0] is True
        assert limiter.hit("k", 2, 60)[0] is False


class TestFactory:
    def test_in_process_when_redis_is_disabled(self, monkeypatch):
        monkeypatch.setenv("REDIS_ENABLED", "false")
        Settings.model_config["env_file"] = None
        settings = Settings(redis_enabled=False)
        assert make_rate_limiter(settings).backend == "memory"

    def test_falls_back_when_redis_is_unreachable(self):
        """An unreachable Redis at start-up is not fatal.

        One container is the default deployment, and a per-process
        limiter is correct for one container.
        """
        settings = Settings(redis_enabled=True, redis_host="127.0.0.1", redis_port=1)
        assert make_rate_limiter(settings).backend == "memory"


@pytest.mark.parametrize(("limit", "window"), [(1, 60), (5, 60), (20, 3600)])
def test_both_backends_agree_on_the_admitted_count(limit, window):
    """The two implementations must not disagree about the limit itself.

    A difference here would mean the behaviour changes when Redis comes
    or goes, which is the kind of thing that only shows up under load.
    """
    local = InProcessWindow()
    shared = RedisWindow(FakeRedis(), fallback=InProcessWindow())

    local_admitted = sum(1 for _ in range(limit + 3) if local.hit("k", limit, window)[0])
    shared_admitted = sum(1 for _ in range(limit + 3) if shared.hit("k", limit, window)[0])
    assert local_admitted == shared_admitted == limit
