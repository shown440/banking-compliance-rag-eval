"""Question answering and the Retrieval Lab.

``/retrieve`` with ``compare_retrievers=true`` is the most useful
debugging endpoint in the service. When an answer is wrong, it
distinguishes three failures that look identical from the outside:

    the passage was never retrieved      → corpus, chunking, or labels
    retrieved but ranked below the cut   → fusion or reranking
    retrieved at rank 1 and ignored      → the prompt or the model

Those have three different fixes. Without per-retriever provenance you
are guessing between them, and guessing is what this project exists to
replace.

একটা উত্তর ভুল হলে তিনটা সম্ভাব্য কারণ বাইরে থেকে একই রকম দেখায়। provenance
ছাড়া অনুমান করা ছাড়া উপায় থাকে না — আর অনুমান বাদ দেওয়াই এই প্রজেক্টের লক্ষ্য।
"""

from __future__ import annotations

import time

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from src.audit.service import AuditService
from src.auth.dependencies import (
    RequireViewer,
)
from src.common.dependencies import (
    DbDep,
    SettingsDep,
    client_ip,
    user_agent,
)
from src.common.schemas.base import cacheable_dump
from src.common.security.audit_schemas import AuditAction
from src.llm.cache import get_answer_cache
from src.rag.dependencies import (
    PipelineDep,
)
from src.rag.generation.schemas import Answer, AskResponse
from src.rag.schemas import (
    AskRequest,
    RetrieverComparison,
    RetrieveRequest,
    RetrieveResponse,
)
from src.rag.streaming import answer_event_stream

router = APIRouter(tags=["query"])


@router.post(
    "/ask",
    response_model=AskResponse,
    summary="Answer a question with citations, or abstain",
)
def ask(
    payload: AskRequest,
    request: Request,
    db: DbDep,
    pipeline: PipelineDep,
    settings: SettingsDep,
    user: RequireViewer,
) -> AskResponse:
    """Full RAG answer. May decline to answer.

    Abstention is a successful response, not an error: it returns 200 with
    ``abstained: true`` and a typed reason. A compliance tool that cannot
    say "this is not in your documents" is worse than no tool, and
    returning 404 for it would make a correct outcome look like a failure.
    """
    cache = get_answer_cache()
    fingerprint = settings.retrieval_fingerprint()
    generator_label = settings.generator_spec.label
    cache_key = cache.build_key(payload.question, fingerprint, generator_label)

    if payload.use_cache:
        cached = cache.get_model(cache_key, Answer)
        if cached is not None:
            answer = cached
            answer.cached = True
            return AskResponse(answer=answer)

    started = time.perf_counter()
    if payload.top_k:
        retrieved = pipeline.retrieve(payload.question, k=payload.top_k)
        retrieval_ms = (time.perf_counter() - started) * 1000
        assert pipeline.generator is not None
        answer = pipeline.generator.generate(payload.question, retrieved)
        answer.retrieval_ms = round(retrieval_ms, 2)
        answer.total_ms = round((time.perf_counter() - started) * 1000, 2)
    else:
        answer = pipeline.ask(payload.question)

    if payload.use_cache and not answer.abstained:
        # Abstentions are not cached. An abstention is frequently caused
        # by a thin index that the next ingestion will fix, and serving a
        # stale "I could not find this" after the document was added
        # would be the most confusing possible behaviour.
        cache.set(cache_key, cacheable_dump(answer))

    AuditService(db).record(
        AuditAction.ANSWER_ABSTAINED if answer.abstained else AuditAction.QUESTION_ASKED,
        actor_id=str(user.id),
        actor_email=user.email,
        actor_role=user.role,
        ip_address=client_ip(request),
        user_agent=user_agent(request),
        resource_type="question",
        payload={
            "question": payload.question,
            "abstained": answer.abstained,
            "abstain_reason": str(answer.abstain_reason) if answer.abstain_reason else None,
            "citations": [c.chunk_id for c in answer.citations],
            "generator": answer.generator,
            "config_fingerprint": answer.config_fingerprint,
            "unsupported_amounts": answer.unsupported_amounts,
        },
        summary=(
            f"Abstained on: {payload.question[:120]}"
            if answer.abstained
            else f"Answered with {answer.citation_count} citation(s): {payload.question[:120]}"
        ),
    )
    db.commit()
    return AskResponse(answer=answer)


@router.post(
    "/ask/stream",
    summary="Answer a question as a server-sent event stream",
    response_class=StreamingResponse,
    responses={
        200: {
            "content": {"text/event-stream": {}},
            "description": (
                "An SSE stream of `stage`, `passages`, `token`, `answer`, "
                "`error` and `done` events. The `answer` event is the "
                "authoritative result; `token` events are an unvalidated "
                "draft and are sent only when STREAM_ANSWER_TOKENS is on."
            ),
        }
    },
)
def ask_stream(
    payload: AskRequest,
    request: Request,
    pipeline: PipelineDep,
    settings: SettingsDep,
    user: RequireViewer,
) -> StreamingResponse:
    """The same answer as ``POST /ask``, reported as it is produced.

    Worth having even with token streaming off. A local model takes
    several seconds to answer, and the difference between a screen that
    says "retrieving → 5 passages found → generating" and one that says
    nothing is the difference between a tool that looks broken and one
    that does not — without showing a single unverified word.

    The response carries ``X-Accel-Buffering: no`` because nginx buffers
    proxied responses by default, which would hold every event until the
    answer was complete and defeat the endpoint entirely.

    token streaming বন্ধ থাকলেও এই endpoint কাজের: "retrieving → 5টা passage
    → generating" দেখানো আর কিছু না দেখানোর পার্থক্যই হলো টুল নষ্ট মনে হওয়া
    আর না হওয়ার পার্থক্য — একটা যাচাই না করা শব্দও না দেখিয়ে।
    """
    stream = answer_event_stream(
        question=payload.question,
        pipeline=pipeline,
        settings=settings,
        user=user,
        use_cache=payload.use_cache,
        top_k=payload.top_k,
        ip_address=client_ip(request),
        user_agent_string=user_agent(request),
    )
    return StreamingResponse(
        stream,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post(
    "/retrieve",
    response_model=RetrieveResponse,
    summary="Retrieval only, with per-retriever provenance",
)
def retrieve(
    payload: RetrieveRequest,
    pipeline: PipelineDep,
    user: RequireViewer,
) -> RetrieveResponse:
    """Return ranked passages without generating an answer.

    No LLM is called, so this is free and fast. Each passage carries the
    rank and score each retriever gave it, plus ``found_by`` — the single
    most informative field for understanding why a result appeared.

    With ``compare_retrievers=true`` it also returns the dense-only and
    sparse-only rankings and, importantly, what each method found that the
    other missed. On a query like "Circular 26 of 2019", the passages only
    the sparse retriever found are the concrete evidence for the hybrid
    design decision.
    """
    started = time.perf_counter()

    if payload.compare_retrievers:
        comparison = pipeline.compare_retrievers(payload.question, k=payload.top_k or None)
        elapsed = (time.perf_counter() - started) * 1000
        return RetrieveResponse(
            question=payload.question,
            query_rewrite=pipeline.query_rewrite,
            passages=comparison["hybrid"][: payload.top_k or pipeline.final_top_k],
            comparison=RetrieverComparison(
                dense_only=comparison["dense_only"],
                sparse_only=comparison["sparse_only"],
                hybrid=comparison["hybrid"],
                sparse_only_wins=[r.chunk.chunk_id for r in comparison["sparse_unique"]],
                dense_only_wins=[r.chunk.chunk_id for r in comparison["dense_unique"]],
            ),
            retrieval_ms=round(elapsed, 2),
        )

    rewritten = pipeline.rewrite(payload.question)
    passages = pipeline.retrieve(payload.question, k=payload.top_k)
    return RetrieveResponse(
        question=payload.question,
        passages=passages,
        retrieval_ms=round((time.perf_counter() - started) * 1000, 2),
        query_rewrite=pipeline.query_rewrite,
        searched_for=rewritten.text if rewritten.changed else None,
    )
