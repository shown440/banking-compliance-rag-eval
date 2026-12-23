"""Application exception hierarchy.

One base class with an HTTP status and a stable machine-readable ``code``.
The API layer translates any of these into a uniform JSON error body
(:mod:`src.api.errors`), which means a route handler never
builds an error response by hand and the frontend can branch on ``code``
instead of parsing English prose.

ত্রুটির বার্তা দুই দর্শকের জন্য: ``message`` মানুষের জন্য, ``code``
প্রোগ্রামের জন্য। দুটো আলাদা রাখলে UI বদলালে backend ছুঁতে হয় না।
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.common.logging import get_logger, request_id_var

if TYPE_CHECKING:  # import cost paid only by type checkers
    from fastapi import FastAPI

log = get_logger(__name__)


class ClauseLensError(Exception):
    """Base class for every expected failure.

    "Expected" is the operative word: these map to 4xx/5xx responses with
    a useful message. An unexpected exception is deliberately NOT one of
    these, so it surfaces as a 500 with a correlation id and a full
    server-side traceback rather than a reassuring message that hides a bug.
    """

    status_code: int = 500
    code: str = "internal_error"

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "message": self.message, "details": self.details}


# ── 400 family ────────────────────────────────────────────────────────


class ValidationError(ClauseLensError):
    status_code = 400
    code = "validation_error"


class ConfigurationError(ClauseLensError):
    """A setting is internally inconsistent or a required extra is absent."""

    status_code = 500
    code = "configuration_error"


class CorpusError(ClauseLensError):
    """The corpus directory is missing, empty, or holds nothing readable."""

    status_code = 400
    code = "corpus_error"


class EmptyIndexError(ClauseLensError):
    """A query arrived before anything was ingested.

    Separated from the generic 400 because the fix is a specific, known
    action — run an ingestion — and the message says exactly that.
    """

    status_code = 409
    code = "empty_index"

    def __init__(self) -> None:
        super().__init__(
            "The index holds no chunks. Ingest a corpus first: "
            "`make ingest` or POST /api/v1/corpus/ingest."
        )


class GoldenDatasetError(ClauseLensError):
    status_code = 400
    code = "golden_dataset_error"


class DimensionMismatchError(ClauseLensError):
    """Stored vectors were produced by a different embedding model.

    The most dangerous class of failure in a RAG system, because nothing
    crashes: cosine similarity between vectors from two different models
    still returns a number, it is just meaningless. Detected explicitly
    and refused, rather than served as an answer.
    """

    status_code = 500
    code = "embedding_dimension_mismatch"

    def __init__(self, expected: int, found: int, stored_model: str) -> None:
        super().__init__(
            f"Index holds {found}-dimensional vectors from '{stored_model}', but "
            f"the configured model produces {expected} dimensions. Similarity "
            "scores across two embedding models are meaningless, so the query "
            "is refused. Run `make reindex` to re-embed the corpus.",
            details={
                "expected_dim": expected,
                "found_dim": found,
                "stored_model": stored_model,
            },
        )


# ── 401 / 403 ─────────────────────────────────────────────────────────


class AuthenticationError(ClauseLensError):
    status_code = 401
    code = "authentication_failed"


class TokenExpiredError(AuthenticationError):
    """Distinct from a bad token: the client should refresh, not re-login."""

    code = "token_expired"


class AccountLockedError(AuthenticationError):
    status_code = 423
    code = "account_locked"


class AuthorizationError(ClauseLensError):
    status_code = 403
    code = "insufficient_role"

    def __init__(self, required: str, actual: str) -> None:
        super().__init__(
            f"This action requires the '{required}' role; you have '{actual}'.",
            details={"required_role": required, "actual_role": actual},
        )


# ── 404 / 409 / 429 ───────────────────────────────────────────────────


class NotFoundError(ClauseLensError):
    status_code = 404
    code = "not_found"

    def __init__(self, resource: str, identifier: str | int) -> None:
        super().__init__(
            f"{resource} '{identifier}' was not found.",
            details={"resource": resource, "id": str(identifier)},
        )


class ConflictError(ClauseLensError):
    status_code = 409
    code = "conflict"


class RateLimitError(ClauseLensError):
    status_code = 429
    code = "rate_limited"

    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__(
            f"Rate limit exceeded. Retry in {retry_after_seconds}s.",
            details={"retry_after_seconds": retry_after_seconds},
        )
        self.retry_after_seconds = retry_after_seconds


# ── LLM / provider family ─────────────────────────────────────────────


class LLMError(ClauseLensError):
    """Any provider-side failure, after retries are exhausted."""

    status_code = 502
    code = "llm_error"


class LLMTimeoutError(LLMError):
    code = "llm_timeout"


class LLMUnavailableError(LLMError):
    """Provider unreachable — a stopped Ollama daemon, a DNS failure.

    The message names the likely cause, because "connection refused" with
    no context sends people hunting through application code when the fix
    is `ollama serve`.
    """

    status_code = 503
    code = "llm_unavailable"


class CostGuardError(ClauseLensError):
    """A paid run was projected to exceed the configured ceiling.

    Raised BEFORE any billable call is made. The whole point is that the
    guard costs nothing to trip.
    """

    status_code = 402
    code = "cost_guard_exceeded"

    def __init__(self, projected_usd: float, ceiling_usd: float, calls: int) -> None:
        super().__init__(
            f"Run aborted before spending: {calls} LLM calls projected at "
            f"${projected_usd:.4f}, above the ${ceiling_usd:.2f} ceiling "
            "(MAX_SPEND_USD_PER_RUN). Lower the question count, switch "
            "LLM_PROVIDER to 'ollama', or raise the ceiling deliberately.",
            details={
                "projected_usd": round(projected_usd, 6),
                "ceiling_usd": ceiling_usd,
                "projected_calls": calls,
            },
        )


class AuditChainError(ClauseLensError):
    """The audit hash chain does not verify — history was altered."""

    status_code = 500
    code = "audit_chain_broken"


# ── Handlers: one JSON error shape for every failure ──────────────────
#
# Two rules are enforced below.
#
# **A known failure is reported honestly.** Anything deriving from
# ``ClauseLensError`` carries a status, a stable ``code`` and a message
# written for the person who hit it.
#
# **An unknown failure is NOT.** An unexpected exception becomes a generic
# 500 with a correlation id, and the traceback goes to the server log
# only. Exception text frequently contains connection strings, file paths
# and fragments of data; returning it to a caller is a real disclosure in
# a financial application. The correlation id is what lets an operator
# find the full detail in the log.
#
# অপ্রত্যাশিত ত্রুটির বিস্তারিত ক্লায়েন্টকে দেওয়া হয় না — exception-এর
# বার্তায় প্রায়ই connection string বা ডেটার অংশ থাকে। শুধু একটা
# correlation id দেওয়া হয়, যেটা দিয়ে লগে পুরো বিবরণ খুঁজে পাওয়া যায়।


def _body(code: str, message: str, details: dict | None = None) -> dict:
    return {
        "code": code,
        "message": message,
        "details": details or {},
        "request_id": request_id_var.get(),
    }


def register_error_handlers(app: FastAPI) -> None:
    """Attach every handler. Called once from the application factory."""

    @app.exception_handler(ClauseLensError)
    async def handle_known(_: Request, exc: ClauseLensError) -> JSONResponse:
        # 4xx is the caller's problem and is logged at info; 5xx is ours
        # and is logged at error with a traceback.
        if exc.status_code >= 500:
            log.error("%s: %s", exc.code, exc.message, exc_info=exc)
        else:
            log.info("%s: %s", exc.code, exc.message)

        headers = {}
        if isinstance(exc, RateLimitError):
            # Standard header, so a client can back off correctly instead
            # of retrying immediately and making the problem worse.
            headers["Retry-After"] = str(exc.retry_after_seconds)

        return JSONResponse(
            status_code=exc.status_code,
            content=_body(exc.code, exc.message, exc.details),
            headers=headers or None,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        """Flatten pydantic's errors into a field-keyed map.

        Shaped so the frontend can map errors straight onto form fields
        with ``form.setFields([{name, errors}])`` rather than parsing
        pydantic's nested location tuples in the browser.
        """
        field_errors: dict[str, list[str]] = {}
        for error in exc.errors():
            location = [str(part) for part in error.get("loc", ()) if part != "body"]
            field = ".".join(location) or "_"
            field_errors.setdefault(field, []).append(str(error.get("msg", "invalid")))

        return JSONResponse(
            # The literal 422 rather than a Starlette constant: the
            # constant was renamed between versions, while a status code
            # is a stable part of the HTTP spec.
            status_code=422,
            content=_body(
                "validation_error",
                "The request body failed validation.",
                {"fields": field_errors},
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        """404s and anything raised as a bare HTTPException."""
        code = {
            401: "authentication_failed",
            403: "insufficient_role",
            404: "not_found",
            405: "method_not_allowed",
        }.get(exc.status_code, "http_error")
        return JSONResponse(
            status_code=exc.status_code,
            content=_body(code, str(exc.detail)),
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        """The backstop. Logs everything, discloses nothing."""
        correlation_id = request_id_var.get()
        log.error(
            "Unhandled %s on %s %s",
            type(exc).__name__,
            request.method,
            request.url.path,
            exc_info=exc,
        )
        return JSONResponse(
            status_code=500,
            content=_body(
                "internal_error",
                "An unexpected error occurred. Quote the request id when "
                "reporting this, so it can be traced in the server log.",
                {"request_id": correlation_id},
            ),
        )
