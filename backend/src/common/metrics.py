"""Prometheus instruments, and the rules about what may be a label.

Three decisions are worth stating, because each of them is a decision a
reader could reasonably have made differently.

**Why a private registry rather than the default one.** `prometheus_client`
installs a process-wide default registry and, on import, a collector for
Python's garbage collector. A private registry keeps this application's
series under this application's control, lets the tests build a clean
registry per case instead of unregistering globals, and means nothing a
dependency decides to export silently appears on our endpoint.

**Why the label sets are so small.** Every distinct combination of label
values is a separate time series held in memory for the process's life. A
raw URL path as a label is therefore an unbounded memory leak driven by
whatever a caller sends: `/documents/1`, `/documents/2`, a scanner's
`/documents/<script>`. Only the *route template* is used, and only values
from a fixed vocabulary — method, status class, outcome, stage.

**Why no question text, user id or document id appears anywhere below.**
Metrics are scraped by whoever can reach the endpoint and are retained far
longer than logs. A counter labelled by question would turn a monitoring
system into an unaudited copy of what every officer asked. Those details
belong in the audit trail, which is access-controlled, hash-chained and
retained deliberately.

তিনটে সিদ্ধান্ত: নিজস্ব registry (global নয়), ছোট label সেট (কাঁচা URL
label হিসেবে ব্যবহার করলে স্মৃতি অসীম বেড়ে যায়), আর কোনো প্রশ্নের লেখা,
ব্যবহারকারীর পরিচয় বা নথির id metric-এ যায় না — ওগুলোর জায়গা audit trail।
"""

from __future__ import annotations

from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram
from prometheus_client import generate_latest as _generate_latest
from prometheus_client.openmetrics.exposition import CONTENT_TYPE_LATEST

#: The exposition content type, re-exported so the router does not have to
#: know which exposition module produced it.
METRICS_CONTENT_TYPE = "text/plain; version=0.0.4; charset=utf-8"

__all__ = [
    "CONTENT_TYPE_LATEST",
    "METRICS_CONTENT_TYPE",
    "REGISTRY",
    "ask_outcomes",
    "build_info",
    "guardrail_suppressions",
    "http_request_duration_seconds",
    "http_requests_total",
    "observe_stage",
    "rag_stage_duration_seconds",
    "render_latest",
]

REGISTRY = CollectorRegistry()

# ── HTTP layer ────────────────────────────────────────────────────────
#
# Labelled by route *template*, not path. `/api/v1/corpus/documents/{doc_id}`
# is one series however many documents exist.

http_requests_total = Counter(
    "clauselens_http_requests_total",
    "HTTP requests completed, by route template, method and status class.",
    labelnames=("method", "route", "status"),
    registry=REGISTRY,
)

http_request_duration_seconds = Histogram(
    "clauselens_http_request_duration_seconds",
    "Wall-clock duration of an HTTP request, by route template.",
    labelnames=("method", "route"),
    # Buckets chosen from what this system actually does: retrieval-only
    # endpoints answer in tens of milliseconds, a generated answer on a
    # local 8B model takes seconds to tens of seconds. Default buckets
    # stop at 10 s and would put every generated answer in +Inf.
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30, 60, 120),
    registry=REGISTRY,
)

# ── RAG pipeline ──────────────────────────────────────────────────────

rag_stage_duration_seconds = Histogram(
    "clauselens_rag_stage_duration_seconds",
    "Duration of one retrieval-augmented generation stage.",
    labelnames=("stage",),
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30, 60),
    registry=REGISTRY,
)

ask_outcomes = Counter(
    "clauselens_ask_outcomes_total",
    (
        "Questions by settled outcome. `abstained` is a correct outcome, "
        "not an error: the abstention rate is a quality signal and is "
        "expected to be non-zero."
    ),
    labelnames=("outcome",),
    registry=REGISTRY,
)

guardrail_suppressions = Counter(
    "clauselens_guardrail_suppressions_total",
    (
        "Answers altered or refused by a guardrail, by which guardrail "
        "fired. The monetary-figure guardrail firing at all means the "
        "generator produced an amount no retrieved passage supports."
    ),
    labelnames=("guardrail",),
    registry=REGISTRY,
)

build_info = Gauge(
    "clauselens_build_info",
    "Always 1. The labels carry the version and the active configuration.",
    labelnames=("version", "app_env", "llm_provider", "embedding_provider"),
    registry=REGISTRY,
)

# ── Vocabularies ──────────────────────────────────────────────────────
#
# Fixed, because a typo in a call site must not create a new series.

STAGE_RETRIEVE = "retrieve"
STAGE_RERANK = "rerank"
STAGE_GENERATE = "generate"
STAGE_VALIDATE = "validate"

OUTCOME_ANSWERED = "answered"
OUTCOME_ABSTAINED = "abstained"
OUTCOME_FAILED = "failed"


def status_class(status_code: int) -> str:
    """Reduce a status code to its class: 200 and 201 are both ``2xx``.

    Per-code labels would multiply the series count by the number of
    status codes for no operational gain — an alert fires on "5xx rate",
    never on "503 rate specifically".
    """
    return f"{status_code // 100}xx"


class observe_stage:  # noqa: N801 — a context manager used as a verb
    """Time one pipeline stage and record it.

    Written as a context manager rather than a decorator because the
    stages are sections *inside* one service function, not functions of
    their own, and splitting them into functions to be able to decorate
    them would be the tail wagging the dog.

    Usage::

        with observe_stage(STAGE_RETRIEVE):
            passages = retriever.search(question)

    একটা stage-এর সময় মাপে। decorator নয় — কারণ stage গুলো আলাদা ফাংশন নয়,
    একটা service ফাংশনের ভেতরের ধাপ।
    """

    __slots__ = ("_started", "stage")

    def __init__(self, stage: str) -> None:
        self.stage = stage
        self._started = 0.0

    def __enter__(self) -> observe_stage:
        from time import perf_counter

        self._started = perf_counter()
        return self

    def __exit__(self, *exc: object) -> None:
        from time import perf_counter

        # Recorded even when the stage raised: a stage that fails slowly
        # is the one worth seeing, and dropping those samples would make
        # the histogram describe only the happy path.
        rag_stage_duration_seconds.labels(stage=self.stage).observe(perf_counter() - self._started)


def render_latest() -> bytes:
    """Serialise the registry in the Prometheus text format."""
    return _generate_latest(REGISTRY)
