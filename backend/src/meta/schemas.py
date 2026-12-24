"""Health, configuration and branding responses.

The health response is deliberately detailed: it reports each dependency
separately, so "the API is up but the reranker never loaded" is visible
rather than hidden behind a single green tick.

প্রতিটা নির্ভরতা আলাদা করে দেখানো হয় — একটা সবুজ টিকের পেছনে সমস্যা লুকায় না।
"""

from __future__ import annotations

from typing import Any, Literal

from src.common.schemas.base import _Response


class HealthResponse(_Response):
    """Deliberately detailed.

    A reviewer opening ``/health`` should be able to see the entire active
    configuration without reading any code: which retrievers are on, which
    models are in use, whether the judge is independent of the generator,
    and whether the run costs money.
    """

    status: Literal["ok", "degraded"]
    version: str
    app_env: str
    database: str
    database_reachable: bool
    redis_reachable: bool | None = None
    #: "redis" when counters are shared across replicas, "memory" when
    #: each process counts alone — in which case the effective limit is
    #: the configured value times the replica count. Published because
    #: that difference is invisible from the outside and matters.
    rate_limit_backend: str
    #: Whether /metrics is being served, and whether spans are actually
    #: being exported — not merely whether the setting is true. A probe
    #: that reports intent rather than fact is a probe that lies the one
    #: time it matters.
    metrics_enabled: bool
    tracing_active: bool
    chunks_indexed: int
    documents_indexed: int
    vector_store: str
    embedding_model: str
    embedding_dim: int
    hybrid_retrieval: bool
    sparse_retriever: str
    reranking: bool
    reranker_model: str | None = None
    chunking_strategy: str
    generator: str
    judge: str | None = None
    judge_is_independent: bool
    llm_reachable: bool | None = None
    is_zero_cost: bool
    golden_questions: int
    synthetic_corpus: bool


class ConfigResponse(_Response):
    """The exact active configuration, with secrets omitted.

    Published because "what settings produced this number?" must be
    answerable without shell access to the server.
    """

    retrieval: dict[str, Any]
    generation: dict[str, Any]
    models: dict[str, Any]
    evaluation: dict[str, Any]
    fingerprint: str


class BrandingResponse(_Response):
    """Unauthenticated: the login page needs the product name and colours."""

    app_name: str
    app_long_name: str
    app_short_name: str
    tagline: str
    organisation: dict[str, str]
    author: dict[str, str]
    repo_url: str
    support_email: str
    jurisdiction: dict[str, str]
    synthetic_corpus_banner: bool
