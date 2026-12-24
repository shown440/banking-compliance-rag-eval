#!/usr/bin/env python3
"""Concurrency measurement: what happens when N people ask at once.

Every latency figure published elsewhere in this repository was measured
**sequentially** — one question, then the next. That measures the
pipeline; it says nothing about what two, ten or fifty simultaneous
callers do to each other. This script closes that gap and writes the
result where every other measured number lives, `data/reports/`.

**Why a script rather than k6 or Locust.** Both are better tools and both
are an install. The project's rule is that a published number comes with
a command a reader can run, and `make loadtest` has to work on a clone
with nothing extra installed. `httpx` is already a dependency because the
LLM providers use it, so this costs nothing to carry.

**Why it reports percentiles and not an average.** A mean hides the
queue. If one request in twenty waits four seconds behind a model that
serves one at a time, the mean moves by 200 ms and p95 moves by four
seconds — and it is p95 that a user experiences as "sometimes it hangs".

**Why the p99 is reported but qualified.** With fewer than a hundred
samples, p99 *is* the slowest sample; it is printed because omitting it
invites someone to compute it anyway, and labelled so nobody quotes it as
if it were stable.

**What this does not measure.** A cold start, a cache that is empty, a
database under concurrent writes, or any network between the client and
the server: it is a loopback test against a warm process. Those limits
are stated beside the result rather than left for a reader to discover.

এখানকার আগের সব latency মাপা হয়েছে একটার পর একটা প্রশ্ন দিয়ে — একসঙ্গে
অনেকজন জিজ্ঞেস করলে কী হয়, সেটা মাপা হয়নি। এই স্ক্রিপ্ট সেটাই মাপে।

Usage::

    python scripts/loadtest.py                         # defaults
    python scripts/loadtest.py --concurrency 20 --requests 200
    python scripts/loadtest.py --endpoint retrieve     # no generation
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import statistics
import sys
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REPORT = REPO_ROOT / "data" / "reports" / "loadtest.json"

#: Questions drawn from the shipped synthetic corpus. Several, not one,
#: because a single repeated question would be served from the answer
#: cache after the first call and the run would measure the cache.
QUESTIONS = [
    "What is the cash transaction reporting threshold?",
    "Within how many days must a suspicious transaction be reported?",
    "What records must be kept for customer due diligence?",
    "Which transactions require enhanced due diligence?",
    "What is the penalty for failing to file a report?",
    "How long must transaction records be retained?",
    "What are the obligations for a politically exposed person?",
    "When must a mobile financial services agent be re-verified?",
]


@dataclass(frozen=True)
class Outcome:
    """One request's result. Durations in milliseconds."""

    status: int
    duration_ms: float
    abstained: bool


@dataclass(frozen=True)
class Report:
    """The whole run, as it is written to disk."""

    endpoint: str
    base_url: str
    concurrency: int
    requests: int
    started_at: str
    wall_seconds: float
    throughput_rps: float
    ok: int
    failed: int
    abstained: int
    p50_ms: float
    p95_ms: float
    p99_ms_unstable: float
    min_ms: float
    max_ms: float
    mean_ms: float
    note: str


async def _login(client: httpx.AsyncClient, email: str, password: str) -> str:
    """Sign in once and reuse the token.

    Signing in per request would measure Argon2 — deliberately expensive —
    rather than the question path, and would trip the login rate limit
    long before the run finished.
    """
    response = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    response.raise_for_status()
    return str(response.json()["access_token"])


async def _one(
    client: httpx.AsyncClient,
    endpoint: str,
    token: str,
    question: str,
) -> Outcome:
    path = "/api/v1/ask" if endpoint == "ask" else "/api/v1/retrieve"
    started = time.perf_counter()
    try:
        response = await client.post(
            path,
            json={"question": question},
            headers={"Authorization": f"Bearer {token}"},
        )
        elapsed = (time.perf_counter() - started) * 1000
        abstained = False
        if response.status_code == 200 and endpoint == "ask":
            abstained = bool(response.json().get("abstained", False))
        return Outcome(response.status_code, elapsed, abstained)
    except httpx.HTTPError:
        # A transport failure is a result, not a crash: "it fell over at
        # 50 concurrent" is exactly what this script exists to find out.
        return Outcome(0, (time.perf_counter() - started) * 1000, False)


async def _run(args: argparse.Namespace) -> Report:
    limits = httpx.Limits(
        max_connections=args.concurrency, max_keepalive_connections=args.concurrency
    )
    timeout = httpx.Timeout(args.timeout)

    async with httpx.AsyncClient(
        base_url=args.base_url, limits=limits, timeout=timeout
    ) as client:
        token = await _login(client, args.email, args.password)

        # A semaphore, not a fixed batch: batches idle while the slowest
        # member finishes, which under-reports throughput and flatters
        # the tail. This keeps exactly `concurrency` requests in flight.
        gate = asyncio.Semaphore(args.concurrency)

        async def guarded(index: int) -> Outcome:
            async with gate:
                return await _one(
                    client,
                    args.endpoint,
                    token,
                    QUESTIONS[index % len(QUESTIONS)],
                )

        started_at = datetime.now(UTC)
        wall_start = time.perf_counter()
        outcomes = await asyncio.gather(*(guarded(i) for i in range(args.requests)))
        wall = time.perf_counter() - wall_start

    durations = sorted(o.duration_ms for o in outcomes)
    ok = [o for o in outcomes if 200 <= o.status < 300]

    return Report(
        endpoint=args.endpoint,
        base_url=args.base_url,
        concurrency=args.concurrency,
        requests=args.requests,
        started_at=started_at.isoformat(timespec="seconds"),
        wall_seconds=round(wall, 2),
        throughput_rps=round(len(outcomes) / wall, 2) if wall else 0.0,
        ok=len(ok),
        failed=len(outcomes) - len(ok),
        abstained=sum(1 for o in outcomes if o.abstained),
        p50_ms=round(_percentile(durations, 0.50), 1),
        p95_ms=round(_percentile(durations, 0.95), 1),
        p99_ms_unstable=round(_percentile(durations, 0.99), 1),
        min_ms=round(durations[0], 1),
        max_ms=round(durations[-1], 1),
        mean_ms=round(statistics.fmean(durations), 1),
        note=(
            "Loopback against a warm process. Excludes cold start, network "
            "latency and concurrent ingestion. p99 is the slowest sample "
            "below 100 requests and should not be quoted as stable."
        ),
    )


def _percentile(sorted_values: list[float], fraction: float) -> float:
    """Nearest-rank percentile.

    Nearest-rank rather than interpolation: an interpolated p95 invents a
    duration no request actually had, and at these sample sizes the
    difference between the two methods is larger than it looks.
    """
    if not sorted_values:
        return 0.0
    rank = max(1, min(len(sorted_values), round(fraction * len(sorted_values))))
    return sorted_values[rank - 1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base-url", default=os.environ.get("LOADTEST_BASE_URL", "http://127.0.0.1:8000"))
    parser.add_argument("--endpoint", choices=("ask", "retrieve"), default="retrieve")
    parser.add_argument("--concurrency", type=int, default=10)
    parser.add_argument("--requests", type=int, default=100)
    parser.add_argument("--timeout", type=float, default=180.0)
    parser.add_argument("--email", default=os.environ.get("LOADTEST_EMAIL", "viewer@example.com"))
    parser.add_argument(
        "--password", default=os.environ.get("LOADTEST_PASSWORD", "ChangeMe#2026")
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_REPORT)
    args = parser.parse_args()

    if args.concurrency > args.requests:
        parser.error("--concurrency cannot exceed --requests")

    try:
        report = asyncio.run(_run(args))
    except httpx.HTTPError as exc:
        print(f"✗ The API at {args.base_url} is not answering: {exc}", file=sys.stderr)
        print("  Start it with: make up", file=sys.stderr)
        return 1

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(asdict(report), indent=2) + "\n")

    print(f"\n  {report.endpoint} · {report.concurrency} concurrent · {report.requests} requests")
    print(f"  ok {report.ok} · failed {report.failed} · abstained {report.abstained}")
    print(f"  p50 {report.p50_ms} ms · p95 {report.p95_ms} ms · max {report.max_ms} ms")
    print(f"  throughput {report.throughput_rps} req/s over {report.wall_seconds} s")
    print(f"  written to {args.out}\n")

    # A failed request is a finding, not a crash — but it must not pass
    # silently either, or a broken run looks like a successful one.
    return 1 if report.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
