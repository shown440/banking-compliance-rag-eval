"""Time, behind one function.

Every timestamp in this system is timezone-aware UTC. Two reasons, both
learned the hard way in financial systems:

1. A naive datetime is ambiguous the moment two processes run in
   different zones, and "which 02:30 did you mean" is unanswerable after
   a daylight-saving transition.
2. Tests need to control time. Going through :func:`now` means a test can
   freeze it without monkeypatching the ``datetime`` module globally.

Display-side conversion to ``DISPLAY_TIMEZONE`` happens in the frontend.
সংরক্ষণ সবসময় UTC; শুধু দেখানোর সময় local timezone.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import UTC, datetime


def _utc_now() -> datetime:
    """The default clock. A named function, not a lambda, so a traceback
    through the time provider is readable."""
    return datetime.now(UTC)


_provider: Callable[[], datetime] = _utc_now


def now() -> datetime:
    """Current instant, timezone-aware, in UTC."""
    return _provider()


def set_time_provider(provider: Callable[[], datetime]) -> None:
    """Replace the clock. Tests only."""
    global _provider
    _provider = provider


def reset_time_provider() -> None:
    global _provider
    _provider = _utc_now


def isoformat(value: datetime | None = None) -> str:
    """ISO-8601 with an explicit offset, never a bare local time."""
    return (value or now()).isoformat()


def monotonic_ms() -> float:
    """Elapsed milliseconds from a monotonic clock.

    For measuring durations, never for timestamps. The wall clock can
    step backwards — an NTP correction mid-request would otherwise report
    a negative latency, and a latency percentile computed from those is
    quietly wrong rather than obviously wrong.

    সময়ের ব্যবধান মাপতে — timestamp-এর জন্য নয়। wall clock পিছিয়ে যেতে পারে,
    তখন latency ঋণাত্মক আসত আর percentile চুপচাপ ভুল হতো।
    """
    return time.perf_counter() * 1000
