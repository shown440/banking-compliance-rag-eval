"""RAG-stage vocabulary: chunking strategies, retrieval provenance, abstention.

These three enums are the RAG pipeline's own contract. ``RetrievalMethod``
is recorded on every passage, which is what lets the ablation attribute an
improvement to a specific component rather than to "the system got
better"; ``AbstainReason`` makes declining to answer a measurable outcome
rather than an error path.

প্রত্যেক passage-এ কোন retriever এনেছে তা লেখা থাকে — এজন্যই ablation
বলতে পারে কোন অংশ কতটা কাজ করল।
"""

from __future__ import annotations

from enum import StrEnum


class ChunkingStrategy(StrEnum):
    """How a document is cut into retrievable units.

    Three exist because the right answer is corpus-dependent, and this
    project measures which one wins instead of asserting it.
    """

    FIXED = "fixed"
    RECURSIVE = "recursive"
    SECTION = "section"


class RetrievalMethod(StrEnum):
    """Which retriever produced a result — recorded on every passage.

    This is the provenance the Retrieval Lab displays, and the reason the
    ablation study can attribute an improvement to a specific component
    rather than to "the system got better".
    """

    DENSE_ONLY = "dense_only"
    SPARSE_ONLY = "sparse_only"
    HYBRID_RRF = "hybrid_rrf"


class AbstainReason(StrEnum):
    """Why the system declined to answer.

    Abstention is a first-class outcome here, not an error path: in a
    compliance setting a confident wrong answer is worse than no answer,
    so each reason is distinguishable and separately measurable.
    """

    NO_PASSAGES = "no_passages_retrieved"
    BELOW_SCORE_FLOOR = "below_relevance_floor"
    MODEL_DECLINED = "model_reported_insufficient_context"
    NO_CITATIONS = "answer_cited_nothing"
    LLM_UNAVAILABLE = "llm_unavailable"
    GENERATION_DISABLED = "generation_disabled"


class DocumentFormat(StrEnum):
    PDF = "pdf"
    TXT = "txt"
    MD = "md"


#: One letter per strategy, embedded in every chunk id. Makes the chunking
#: strategy that produced a chunk visible in the id itself, so a golden
#: label mismatch is diagnosable by eye rather than by query.
#:
#: chunk id-তে strategy-র অক্ষরটাই বলে দেয় কোন strategy এটা বানিয়েছে —
#: তাই label না মিললে চোখেই ধরা পড়ে।
STRATEGY_LETTER: dict[str, str] = {
    ChunkingStrategy.FIXED: "f",
    ChunkingStrategy.RECURSIVE: "r",
    ChunkingStrategy.SECTION: "s",
}
