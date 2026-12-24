# ADR 0004 — Synchronous SQLAlchemy, not async

**Status:** Accepted · **Date:** 2026-12-04

## Context

FastAPI supports both `async def` and `def` route handlers. The
conventional choice for a new FastAPI service is async SQLAlchemy with
`asyncpg`.

The expensive work in this service is **not** I/O-bound:

| Operation | Cost | Nature |
|---|---|---|
| Embedding a query | ~5–15 ms | CPU (or GPU) |
| Cross-encoder reranking 20 candidates | ~70 ms | CPU-bound, dominant |
| A pgvector HNSW query | ~2–5 ms | I/O |
| LLM generation | 2–10 s | I/O (an HTTP call) |

## Decision

**Synchronous SQLAlchemy 2.0 with psycopg 3.** Every route handler is
`def`, so FastAPI runs it in its worker threadpool.

## Reasoning

The reranker is a PyTorch forward pass. In an async handler it would run
**on the event loop**, blocking every other request on the process for its
full duration — a 70 ms stall on every concurrent request, which is worse
than any gain async offers here. Avoiding that requires wrapping each
call in `run_in_threadpool`, at which point the async machinery is being
carried without being used.

A `def` handler already runs in a thread, so the blocking work is off the
event loop by construction rather than by remembering to wrap it.

The async/sync boundary is also where a specific class of bug lives:
calling a sync function from async code silently blocks the loop, and
nothing in the type system objects. Not having the boundary removes the
bug class.

## Alternatives considered

**Async SQLAlchemy with `asyncpg`, offloading CPU work with
`anyio.to_thread.run_sync`.** Rejected. It yields the same concurrency for
this workload while adding a bridging layer, a second set of session
semantics, and a hazard that is invisible when you get it wrong.

**Async for the API, sync for the CLI.** Rejected outright: two code paths
for every operation. This project deliberately shares every meaningful
path between the CLI and the API, so a feature cannot exist in one and not
the other.

## Consequences

### What this buys

One session model, one code path shared by the CLI, the API and the test
suite, and no possibility of blocking the event loop.

### What it costs

**The threadpool is a bounded resource.** FastAPI's default is 40 threads;
each concurrent request holds one for its duration. A long LLM call
occupies a thread for seconds. At high concurrency with a slow provider,
the pool is the bottleneck — where an async implementation would not be.

The honest accounting: this is a measurement harness and a portfolio
demonstration, not a service facing thousands of concurrent users. If it
were, the correct fix is not to rewrite the data layer but to move
generation onto a job queue, which is the right architecture at that scale
regardless of async.

**Measured, not asserted.** `make loadtest` drives the real HTTP retrieval
path at 1, 10 and 25 concurrent callers. Throughput saturates at about
**17 requests per second**: p50 rises from 78 ms at one caller to 563 ms at
ten and 1,291 ms at twenty-five, with no gain in capacity past ten. That is
the threadpool and the CPU-bound reranker behaving exactly as this decision
predicted. The table is in
[ENGINEERING-GUIDE.md §8.6](../../ENGINEERING-GUIDE.md#86-concurrency--what-happens-when-people-ask-at-the-same-time).

**পরিমাপ করা হয়েছে।** `make loadtest` দিয়ে ১, ১০ আর ২৫ জন একসাথে প্রশ্ন করলে
কী হয় মাপা আছে — throughput প্রায় ১৭ req/s-এ থেমে যায়, অর্থাৎ এই সিদ্ধান্ত
যা বলেছিল ঠিক তাই।

**Revisit when** sustained concurrency exceeds the threadpool, or
generation moves to a queue. Neither condition holds now, and both are
observable rather than speculative.
