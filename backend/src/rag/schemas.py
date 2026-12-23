"""RAG API contracts and the cross-stage evidence contract.

Two kinds of model live here, and the distinction matters:

**API schemas** (``AskRequest``, ``RetrieveResponse``, …) are the HTTP
boundary — what a client may send and will receive.

**Cross-stage contracts** (``Document``, ``Chunk``, ``Retrieved``) are what
the pipeline's own stages hand each other. They are not HTTP shapes; they
are the type that makes a stage replaceable, because a new retriever only
has to produce ``Retrieved`` to drop into the existing pipeline.

LLM-produced shapes are **not** here — they are untrusted output and live
in :mod:`src.rag.generation.schemas`, validated before use.

দুই ধরনের model: HTTP-র সীমানা, আর pipeline-এর নিজস্ব চুক্তি। LLM যা
বানায় সেটা আলাদা মডিউলে, কারণ তা অবিশ্বস্ত ইনপুট।
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, computed_field

from src.common.schemas.base import _Request, _Response
from src.constants import MAX_QUESTION_CHARS, MIN_QUESTION_CHARS
from src.rag.constants import (
    STRATEGY_LETTER,
    ChunkingStrategy,
    DocumentFormat,
    RetrievalMethod,
)


class _Frozen(BaseModel):
    """Immutable base for values that are recorded and must not drift."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class Document(BaseModel):
    """A source document, after text extraction and before chunking."""

    model_config = ConfigDict(extra="forbid")

    doc_id: str = Field(description="Stable 12-hex-char id derived from the filename")
    source_path: str
    title: str
    text: str
    doc_format: DocumentFormat = DocumentFormat.TXT
    page_count: int = 0
    #: SHA-256 of the whitespace-normalised body. Re-ingesting unchanged
    #: content is a no-op; an edited document is detected as new.
    content_sha256: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def char_count(self) -> int:
        return len(self.text)


class Chunk(BaseModel):
    """One retrievable unit — the atom of this entire system.

    ``citation`` is the human-verifiable reference that goes in an answer.
    A compliance answer citing "BFIU Guidelines" is useless; one citing
    "BFIU Guidelines — §4.2 (p.17)" can be checked by a person in ten
    seconds, which is the entire difference between a demo and a tool.
    """

    model_config = ConfigDict(extra="forbid")

    chunk_id: str
    doc_id: str
    doc_title: str
    text: str
    index: int
    page: int | None = None
    section: str | None = None
    section_heading: str | None = None
    char_start: int = 0
    char_end: int = 0
    strategy: ChunkingStrategy = ChunkingStrategy.SECTION
    #: Content hash, used to reuse a cached embedding across re-ingestions.
    content_sha256: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def citation(self) -> str:
        """Human-readable, verifiable source reference."""
        parts = [self.doc_title]
        if self.section:
            parts.append(f"§{self.section}")
        if self.page is not None:
            parts.append(f"p.{self.page}")
        return " — ".join(parts)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def char_count(self) -> int:
        return len(self.text)

    @staticmethod
    def build_id(doc_id: str, strategy: str, index: int) -> str:
        """The one place a chunk id is constructed.

        Centralised because the format is a published contract: golden
        labels contain these strings, and changing the format invalidates
        every label a person hand-wrote.
        """
        letter = STRATEGY_LETTER.get(strategy, "x")
        return f"{doc_id}:{letter}{index:04d}"


class IngestStats(BaseModel):
    """What an ingestion run did. Returned by the API and printed by the CLI."""

    documents_loaded: int
    documents_skipped: int = 0
    chunks_created: int
    chunks_embedded: int
    chunks_reused_from_cache: int = 0
    strategy: ChunkingStrategy
    mean_chunk_chars: int
    median_chunk_chars: int = 0
    embedding_model: str
    embedding_dim: int
    total_chunks_in_store: int
    duration_seconds: float
    warnings: list[str] = Field(default_factory=list)


class Retrieved(BaseModel):
    """A chunk together with the full story of how it was found.

    Every score is kept, not just the winning one. ``score`` is whatever
    the final ranking stage produced (RRF value, or the rerank score once
    reranking has run), while ``dense_*``, ``sparse_*`` and ``rerank_score``
    preserve each stage's own verdict.
    """

    model_config = ConfigDict(extra="forbid")

    chunk: Chunk
    score: float
    dense_score: float | None = None
    dense_rank: int | None = None
    sparse_score: float | None = None
    sparse_rank: int | None = None
    rrf_score: float | None = None
    rerank_score: float | None = None
    final_rank: int = 0
    retrieval_method: RetrievalMethod = RetrievalMethod.HYBRID_RRF

    @computed_field  # type: ignore[prop-decorator]
    @property
    def found_by(self) -> str:
        """``dense`` | ``sparse`` | ``both`` — colour-coded in the UI.

        The most informative single field in the Retrieval Lab: a passage
        found by both retrievers is one the two methods agree on, which is
        exactly what RRF is designed to reward.
        """
        has_dense = self.dense_rank is not None
        has_sparse = self.sparse_rank is not None
        if has_dense and has_sparse:
            return "both"
        if has_sparse:
            return "sparse"
        if has_dense:
            return "dense"
        return "unknown"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def rank_movement(self) -> int | None:
        """How far reranking moved this passage. Negative = promoted.

        Quantifies what reranking is actually doing. If this is zero
        everywhere, the cross-encoder is adding latency and nothing else,
        and the ablation table will say so.
        """
        if self.rerank_score is None:
            return None
        before = self.dense_rank or self.sparse_rank
        if before is None or self.final_rank == 0:
            return None
        return self.final_rank - before


class AskRequest(_Request):
    question: str = Field(min_length=MIN_QUESTION_CHARS, max_length=MAX_QUESTION_CHARS)
    #: Overrides FINAL_TOP_K for this one call. Capped, because a caller
    #: asking for 200 passages would blow past the model's context window
    #: and silently truncate the very evidence it needs.
    top_k: int | None = Field(default=None, ge=1, le=20)
    #: Set false to bypass the answer cache — used when demonstrating that
    #: two identical questions really do hit the same configuration.
    use_cache: bool = True


class RetrieveRequest(_Request):
    question: str = Field(min_length=MIN_QUESTION_CHARS, max_length=MAX_QUESTION_CHARS)
    top_k: int | None = Field(default=None, ge=1, le=50)
    #: Compare retrievers side by side in one call. The Retrieval Lab uses
    #: this to show what dense-only would have returned versus hybrid,
    #: which is the clearest possible demonstration of why hybrid is there.
    compare_retrievers: bool = False


class RetrieverComparison(_Response):
    """Three ranked lists for one question, for the Retrieval Lab."""

    dense_only: list[Retrieved] = Field(default_factory=list)
    sparse_only: list[Retrieved] = Field(default_factory=list)
    hybrid: list[Retrieved] = Field(default_factory=list)
    #: Passages only the sparse retriever found. On regulatory text these
    #: are usually exact references — circular numbers, section ids — and
    #: they are the concrete evidence for the hybrid design decision.
    sparse_only_wins: list[str] = Field(default_factory=list)
    dense_only_wins: list[str] = Field(default_factory=list)


class RetrieveResponse(_Response):
    question: str
    passages: list[Retrieved] = Field(default_factory=list)
    comparison: RetrieverComparison | None = None
    retrieval_ms: float = 0.0
    #: The active query-rewriting strategy: none, expand or hyde.
    query_rewrite: str = "none"
    #: The text actually searched for, when rewriting changed it.
    #: ``None`` when the question was used as asked.
    #:
    #: Published because a rewriting stage that changes results
    #: invisibly cannot be debugged: "why did this passage come back?"
    #: has no answer if the searched-for text is not shown.
    #:
    #: কী লেখা দিয়ে খোঁজা হয়েছে সেটা দেখানো হয় — নইলে ফলাফল কেন বদলালো
    #: তা বোঝার উপায় থাকে না।
    searched_for: str | None = None
