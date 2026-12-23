"""Server-sent events for one question.

Why SSE and not WebSockets: the data flows one way, the connection is
short-lived, and SSE is plain HTTP — it passes through the same auth
middleware, the same rate limiter and the same audit path as every other
request. A WebSocket would need all three re-implemented on a second
transport, which is how a second, weaker authorisation path gets built by
accident.

Why a POST and not ``EventSource``: ``EventSource`` cannot set an
``Authorization`` header, so the alternatives are a token in the query
string — which lands in every access log and proxy cache — or a
fetch-based reader. The frontend reads the stream with ``fetch``.

একমুখী, অল্পক্ষণের সংযোগ — তাই SSE, আর এটা সাধারণ HTTP বলে auth, rate
limit, audit সব একই পথে চলে। `EventSource` Authorization header পাঠাতে
পারে না, তাই token URL-এ দিতে হতো, যা access log-এ থেকে যায়।

The event vocabulary, and the contract each event carries:

``stage``     one of the pipeline's steps started or finished. Always
              sent, and the reason the endpoint is worth having even with
              token streaming off: "retrieving" → "generating" is the
              difference between a frozen screen and a working one.
``passages``  the retrieved context, as soon as retrieval finishes and
              BEFORE generation starts. A reader can begin checking the
              evidence while the model is still writing.
``token``     a piece of the DRAFT answer. Sent only when
              ``STREAM_ANSWER_TOKENS`` is on, because nothing in it has
              been validated yet.
``answer``    the validated answer, identical to what ``POST /ask``
              returns. This is the authoritative result; a client must
              replace any draft it displayed with this.
``error``     generation could not complete. Terminal.
``done``      the stream is finished. Sent even after an error, so a
              client has exactly one place to clean up.

There is no heartbeat, deliberately. The handlers here are synchronous
(ADR 0004), so while the model is generating, the generator is blocked
inside the provider call and cannot emit anything — a keep-alive setting
would be a knob that does nothing. With token streaming off, generation is
therefore one silent span of up to ``LLM_TIMEOUT_SECONDS``, so any proxy
in front of this endpoint needs a read timeout at least that long. The
deployment notes say so, and the alternative — a background thread purely
to emit colons — buys nothing a longer proxy timeout does not.

heartbeat নেই, ইচ্ছে করেই: handler synchronous, তাই generation চলাকালীন
generator আটকে থাকে, কিছু পাঠাতে পারে না। তাই proxy-র read timeout
LLM_TIMEOUT_SECONDS-এর চেয়ে বড় হতে হবে।
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

from src.audit.service import AuditService
from src.auth.models import User
from src.common.clock import monotonic_ms
from src.common.logging import get_logger
from src.common.schemas.base import cacheable_dump
from src.common.security.audit_schemas import AuditAction
from src.config import Settings
from src.database import session_scope
from src.exceptions import ClauseLensError
from src.llm.cache import get_answer_cache
from src.rag.generation.schemas import Answer
from src.rag.service import RAGPipeline

log = get_logger(__name__)


def sse_frame(event: str, data: Any) -> str:
    """One SSE frame.

    The JSON is emitted without newlines because a newline inside a
    ``data:`` line terminates the field, and a pretty-printed payload
    would arrive as several truncated frames. ``separators`` is what
    guarantees that, not formatting luck.
    """
    payload = json.dumps(data, separators=(",", ":"), default=str)
    return f"event: {event}\ndata: {payload}\n\n"


def _passage_payload(answer_passages: list[Any]) -> list[dict[str, Any]]:
    return [passage.model_dump(mode="json") for passage in answer_passages]


def answer_event_stream(
    *,
    question: str,
    pipeline: RAGPipeline,
    settings: Settings,
    user: User,
    use_cache: bool = True,
    top_k: int | None = None,
    ip_address: str | None = None,
    user_agent_string: str | None = None,
) -> Iterator[str]:
    """Run one question, reporting progress as it goes.

    The audit row is written from inside this generator, using its own
    session. The request's session is closed when the handler returns,
    which for a streaming response is BEFORE the work happens — writing
    through it would either fail or, worse, succeed against a connection
    already returned to the pool.

    audit row এই generator-এর ভেতর থেকেই নিজের session-এ লেখা হয়: streaming
    response-এ handler আগে শেষ হয়, কাজ পরে চলে।

    Every failure is reported as an ``error`` event rather than raised.
    Once the response has started, FastAPI's error handlers can no longer
    change the status code, so an exception escaping here would appear to
    the client as a silently truncated stream.
    """
    started = monotonic_ms()
    cache = get_answer_cache()
    cache_key = cache.build_key(
        question, settings.retrieval_fingerprint(), settings.generator_spec.label
    )

    try:
        if use_cache:
            cached_answer = cache.get_model(cache_key, Answer)
            if cached_answer is not None:
                cached_answer.cached = True
                yield sse_frame(
                    "stage",
                    {"stage": "cached", "elapsed_ms": monotonic_ms() - started},
                )
                yield sse_frame("passages", {"passages": _passage_payload(cached_answer.retrieved)})
                yield sse_frame("answer", {"answer": cached_answer.model_dump(mode="json")})
                yield sse_frame("done", {"elapsed_ms": monotonic_ms() - started})
                return

        yield sse_frame("stage", {"stage": "retrieving", "elapsed_ms": monotonic_ms() - started})
        retrieved = pipeline.retrieve(question, k=top_k)
        retrieval_ms = monotonic_ms() - started
        yield sse_frame(
            "passages",
            {
                "passages": _passage_payload(retrieved),
                "retrieval_ms": retrieval_ms,
            },
        )

        if pipeline.generator is None:
            yield sse_frame(
                "error",
                {
                    "code": "llm_disabled",
                    "message": (
                        "Generation is disabled (LLM_ENABLED=false). Retrieval "
                        "still works — the passages above are the result."
                    ),
                },
            )
            yield sse_frame("done", {"elapsed_ms": monotonic_ms() - started})
            return

        yield sse_frame("stage", {"stage": "generating", "elapsed_ms": monotonic_ms() - started})

        stream = pipeline.generator.generate_stream(question, retrieved)
        while True:
            try:
                piece = next(stream)
            except StopIteration as finished:
                answer = finished.value
                break
            if settings.stream_answer_tokens:
                # A DRAFT. Nothing in it has been checked yet, and the
                # client is required to replace it with the `answer`
                # event — the field name says so rather than leaving it
                # to the client's good intentions.
                yield sse_frame("token", {"draft": piece})

        yield sse_frame("stage", {"stage": "validating", "elapsed_ms": monotonic_ms() - started})
        answer.retrieval_ms = round(retrieval_ms, 2)
        answer.total_ms = round(monotonic_ms() - started, 2)

        if use_cache and not answer.abstained:
            # Same rule as `POST /ask`: abstentions are not cached,
            # because the next ingestion often fixes them.
            cache.set(cache_key, cacheable_dump(answer))

        yield sse_frame("answer", {"answer": answer.model_dump(mode="json")})

        with session_scope() as session:
            AuditService(session).record(
                AuditAction.ANSWER_ABSTAINED if answer.abstained else AuditAction.QUESTION_ASKED,
                actor_id=str(user.id),
                actor_email=user.email,
                actor_role=user.role,
                ip_address=ip_address,
                user_agent=user_agent_string,
                resource_type="question",
                payload={
                    "question": question,
                    "abstained": answer.abstained,
                    "abstain_reason": (
                        str(answer.abstain_reason) if answer.abstain_reason else None
                    ),
                    "citations": [c.chunk_id for c in answer.citations],
                    "generator": answer.generator,
                    "config_fingerprint": answer.config_fingerprint,
                    "unsupported_amounts": answer.unsupported_amounts,
                    "streamed": True,
                },
                summary=(
                    f"Abstained on (streamed): {question[:110]}"
                    if answer.abstained
                    else f"Answered (streamed) with {answer.citation_count} "
                    f"citation(s): {question[:110]}"
                ),
            )

        yield sse_frame("done", {"elapsed_ms": monotonic_ms() - started})

    except ClauseLensError as exc:
        log.error("Streamed answer failed: %s", exc)
        yield sse_frame("error", {"code": exc.code, "message": str(exc)})
        yield sse_frame("done", {"elapsed_ms": monotonic_ms() - started})
    except Exception as exc:  # pragma: no cover - defensive
        # An unexpected failure must still close the stream cleanly. A
        # truncated SSE connection looks to a browser like a network
        # problem, and the reader would retry a question that will fail
        # again for a reason nobody can see.
        log.exception("Unexpected failure while streaming an answer")
        yield sse_frame(
            "error",
            {"code": "internal_error", "message": f"{type(exc).__name__}: {exc}"},
        )
        yield sse_frame("done", {"elapsed_ms": monotonic_ms() - started})
