"""Health, configuration and branding.

``/health`` is deliberately verbose. A reviewer opening it should see the
entire active configuration without reading any code: which retrievers
are on, which models are in use, whether the judge is independent of the
generator, and whether the deployment can bill anyone. "What settings
produced this number?" must be answerable over HTTP.

/health ইচ্ছাকৃতভাবে বিস্তারিত — কোড না পড়েই পুরো সক্রিয় কনফিগ দেখা যায়।
"কোন সেটিং দিয়ে এই সংখ্যা এলো?" এই প্রশ্নের উত্তর HTTP দিয়েই পাওয়া উচিত।
"""

from __future__ import annotations

import contextlib
from typing import Literal

from fastapi import APIRouter, Header, Response, status

from src import __version__
from src.audit.service import AuditService
from src.auth.dependencies import CurrentUser
from src.common import metrics
from src.common.branding import branding_payload
from src.common.dependencies import DbDep, SettingsDep
from src.common.rate_limit import get_rate_limiter
from src.common.security.audit_schemas import AuditAction
from src.common.tracing import tracing_active
from src.database import check_database
from src.exceptions import AuthenticationError, NotFoundError
from src.harness.golden import load_golden
from src.llm.cache import get_answer_cache
from src.llm.dependencies import registry
from src.meta.schemas import BrandingResponse, ConfigResponse, HealthResponse
from src.rag.dependencies import PipelineDep

router = APIRouter(tags=["meta"])


@router.get("/health", response_model=HealthResponse, summary="Status and active configuration")
def health(db: DbDep, settings: SettingsDep) -> HealthResponse:
    """Unauthenticated liveness and configuration probe.

    Never raises. A health endpoint that can fail with a 500 is useless to
    an orchestrator: it cannot distinguish "the service is unhealthy" from
    "the health check itself is broken".
    """
    database_ok, _ = check_database()
    cache_reachable = get_answer_cache().is_reachable()
    rate_limit_backend = get_rate_limiter().backend

    chunks = 0
    documents = 0
    if database_ok:
        try:
            from src.providers.vector_store import make_store

            store = make_store(settings.vector_store, session=db)
            chunks = store.count()
            documents = store.document_count()
        except Exception:
            pass

    llm_reachable: bool | None = None
    if registry.generator_client is not None:
        llm_reachable, _ = registry.generator_client.health()

    golden_count = 0
    # An absent or unreadable golden set is not an unhealthy service —
    # the count is informational, so the failure is suppressed rather
    # than propagated out of a health probe.
    with contextlib.suppress(Exception):
        golden_count = len(load_golden())

    # "degraded" rather than "down": the API can still serve /branding and
    # /health with no database, and an orchestrator should be told the
    # difference between partial and total failure.
    status: Literal["ok", "degraded"] = "ok" if database_ok else "degraded"

    return HealthResponse(
        status=status,
        version=__version__,
        app_env=settings.app_env,
        database=settings.database_url_safe,
        database_reachable=database_ok,
        redis_reachable=cache_reachable,
        rate_limit_backend=rate_limit_backend,
        metrics_enabled=settings.metrics_enabled,
        tracing_active=tracing_active(),
        chunks_indexed=chunks,
        documents_indexed=documents,
        vector_store=settings.vector_store,
        embedding_model=settings.embedding_model,
        embedding_dim=settings.embedding_dim,
        hybrid_retrieval=settings.use_hybrid,
        sparse_retriever=settings.sparse_retriever,
        reranking=settings.use_rerank,
        reranker_model=settings.reranker_model if settings.use_rerank else None,
        chunking_strategy=settings.chunking_strategy,
        generator=settings.generator_spec.label,
        judge=settings.judge_spec.label if settings.judge_enabled else None,
        judge_is_independent=settings.judge_is_independent,
        llm_reachable=llm_reachable,
        is_zero_cost=settings.is_zero_cost,
        golden_questions=golden_count,
        synthetic_corpus=settings.synthetic_corpus_banner,
    )


@router.get("/branding", response_model=BrandingResponse, summary="Public product identity")
def branding(settings: SettingsDep) -> BrandingResponse:
    """Unauthenticated: the login page needs the product name before a token exists."""
    return BrandingResponse(**branding_payload(settings))


@router.get("/config", response_model=ConfigResponse, summary="Exact active configuration")
def config(
    pipeline: PipelineDep,
    settings: SettingsDep,
    user: CurrentUser,
    db: DbDep,
) -> ConfigResponse:
    """The configuration that produced the current results.

    Authenticated and audited. Not because the values are secret — no
    secret is included — but because "who inspected the configuration and
    when" is part of a complete audit trail for a regulated tool.
    """
    AuditService(db).record(
        AuditAction.CONFIG_INSPECTED,
        actor_id=str(user.id),
        actor_email=user.email,
        actor_role=user.role,
        summary=f"{user.email} inspected the active configuration",
    )
    db.commit()

    return ConfigResponse(
        retrieval={
            "use_hybrid": pipeline.use_hybrid,
            "sparse_retriever": pipeline.retriever.sparse_name,
            "rrf_k": settings.rrf_k,
            "retrieval_top_k": pipeline.retrieval_top_k,
            "final_top_k": pipeline.final_top_k,
            "use_rerank": pipeline.use_rerank,
            "use_mmr": pipeline.use_mmr,
            "mmr_lambda": settings.mmr_lambda if pipeline.use_mmr else None,
            "chunking_strategy": str(pipeline.chunking_strategy),
            "chunk_size": settings.chunk_size,
            "chunk_overlap": settings.chunk_overlap,
            "vector_store": pipeline.store.kind,
        },
        generation={
            "min_context_score": settings.min_context_score,
            "strict_citation_validation": settings.strict_citation_validation,
            "require_at_least_one_citation": settings.require_at_least_one_citation,
            "max_context_chars": settings.max_context_chars,
            "answer_max_words": settings.answer_max_words,
            "temperature": settings.llm_temperature,
        },
        models={
            "embedding_provider": settings.embedding_provider,
            "embedding_model": settings.embedding_model,
            "embedding_dim": settings.embedding_dim,
            "reranker_model": pipeline.reranker.model_name,
            "generator": settings.generator_spec.label,
            "generator_tier": settings.generator_spec.tier,
            "judge": settings.judge_spec.label if settings.judge_enabled else None,
            "judge_tier": settings.judge_spec.tier,
            "judge_is_independent": settings.judge_is_independent,
            "judge_samples": settings.judge_samples,
            "is_zero_cost": settings.is_zero_cost,
        },
        evaluation={
            "recall_ceiling_k": settings.eval_recall_ceiling_k,
            "bootstrap_enabled": settings.eval_bootstrap_enabled,
            "bootstrap_samples": settings.eval_bootstrap_samples,
            "confidence_level": settings.eval_confidence_level,
            "significance_test": settings.eval_significance_test,
            "permutation_samples": settings.eval_permutation_samples,
            "alpha": settings.eval_significance_alpha,
            "random_seed": settings.eval_random_seed,
            "gate_enabled": settings.eval_gate_enabled,
        },
        fingerprint=pipeline.config_fingerprint(),
    )


@router.get(
    "/metrics",
    summary="Prometheus exposition",
    response_class=Response,
    responses={
        200: {"content": {metrics.METRICS_CONTENT_TYPE: {}}},
        401: {"description": "A metrics token is configured and was not supplied"},
        404: {"description": "Metrics are disabled"},
    },
)
def prometheus_metrics(
    settings: SettingsDep,
    authorization: str = Header(default=""),
) -> Response:
    """Counters and histograms for a scraper.

    **Why this route carries no `response_model`.** Prometheus consumes a
    line-based text format, not JSON. This is one of the few places where
    returning a raw ``Response`` is right rather than lazy, and the
    content type is declared above so the OpenAPI document still
    describes it.

    **Why disabled means 404 and not 403.** A 403 confirms the endpoint
    exists and is merely closed, which is a fact worth not confirming to
    an unauthenticated caller. When the operator turns metrics off, the
    route behaves as though it were never mounted.

    **Why the token is compared in constant time.** A naive ``==`` leaks
    the shared secret one byte at a time to a caller who can measure the
    response; `secrets.compare_digest` is the standard answer and costs
    nothing here.

    **What is NOT in the output:** no question text, no user identity, no
    document id. See the module docstring of ``common/metrics.py`` for
    why that is a deliberate boundary rather than an oversight.

    Prometheus লাইন-ভিত্তিক টেক্সট পড়ে, JSON নয় — তাই এখানে raw Response।
    metrics বন্ধ থাকলে 404 (403 দিলে endpoint-টার অস্তিত্বই জানিয়ে দেওয়া হয়)।
    """
    if not settings.metrics_enabled:
        raise NotFoundError("endpoint", "metrics")

    if settings.metrics_token:
        import secrets

        supplied = authorization.removeprefix("Bearer ").strip()
        if not secrets.compare_digest(supplied, settings.metrics_token):
            raise AuthenticationError("A valid metrics token is required.")

    metrics.build_info.labels(
        version=__version__,
        app_env=settings.app_env,
        llm_provider=settings.llm_provider,
        embedding_provider=settings.embedding_provider,
    ).set(1)

    return Response(
        content=metrics.render_latest(),
        media_type=metrics.METRICS_CONTENT_TYPE,
        status_code=status.HTTP_200_OK,
    )
