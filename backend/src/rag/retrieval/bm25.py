"""Lexical retrieval — BM25 in process, or Postgres full-text in the database.

Why a lexical retriever is not optional on regulatory text
─────────────────────────────────────────────────────────
Dense embeddings capture meaning and are weak on exact tokens. On legal
text that is not a rough edge, it is *the* failure mode:

    "Circular 26 of 2019" and "Circular 24 of 2018" sit almost on top of
    each other in embedding space, because the semantic distance between
    two circular numbers is nearly nil. The LEGAL distance is total — one
    supersedes the other.

Lexical matching gets those exactly right. Its own blind spot is synonymy:
a query for "cash reporting duty" misses a passage phrased "obligation to
report currency transactions". Each method's weakness is the other's
strength, which is why both run and their rankings are fused.

আইনি লেখায় সংখ্যা আর ধারা-নম্বর হুবহু মেলাতে হয় — embedding সেটা পারে না।
তাই lexical retriever বাদ দেওয়ার সুযোগ নেই।

Two implementations, chosen by configuration: ``bm25`` keeps the index in
process (exact, portable, memory-resident) and ``postgres_fts`` pushes the
work into the database (shared across replicas, no refresh needed).
"""

from __future__ import annotations

import re
import time
from typing import Protocol

import numpy as np

from src.common.logging import get_logger
from src.config import get_settings
from src.providers.vector_store.base import (
    ScoredChunk,
    SupportsSparseSearch,
    VectorStore,
)
from src.rag.schemas import Chunk

log = get_logger(__name__)

#: "Section 4.2.1" must become ["section", "4.2.1"], not
#: ["section", "4", "2", "1"] — otherwise the sparse retriever loses the
#: one thing it was brought in to match. Same for "3(a)" and "26/2019".
TOKEN_PATTERN = re.compile(r"[a-z0-9]+(?:[./][0-9a-z]+)*(?:\([a-z0-9]+\))?")

#: Terms that carry no retrieval signal but inflate BM25's document-length
#: normalisation. Deliberately short: aggressive stop-word removal on legal
#: text is dangerous, because "shall" and "not" change a provision's meaning.
_MINIMAL_STOPWORDS = frozenset(
    {"the", "a", "an", "of", "to", "in", "is", "are", "for", "and", "or", "be"}
)


def tokenize(text: str, drop_stopwords: bool = False) -> list[str]:
    """Lowercase tokeniser preserving regulatory reference forms."""
    tokens = TOKEN_PATTERN.findall(text.lower())
    if drop_stopwords:
        return [t for t in tokens if t not in _MINIMAL_STOPWORDS]
    return tokens


class SparseRetriever(Protocol):
    """Lexical retrieval, behind one method."""

    def search(self, query: str, k: int) -> list[ScoredChunk]: ...

    def refresh(self) -> None:
        """Rebuild any in-process index after the corpus changes."""
        ...

    @property
    def name(self) -> str: ...


class BM25Retriever:
    """Okapi BM25 over an in-process index.

    Honest limitation, stated in the README rather than discovered later:
    the index is held in memory and rebuilt on every ingestion. For the
    thousands of chunks this project handles that costs milliseconds. For
    millions it is untenable — both the rebuild time and the resident
    memory. ``SPARSE_RETRIEVER=postgres_fts`` is the path that scales, and
    it exists so this trade-off is a choice rather than a ceiling.

    BM25 index মেমোরিতে থাকে আর প্রতি ingestion-এ আবার তৈরি হয় — হাজার
    chunk-এ ঠিক আছে, মিলিয়নে নয়। সেজন্যই postgres_fts বিকল্পটা আছে।
    """

    def __init__(self, store: VectorStore) -> None:
        self._store = store
        self._index = None
        self._chunks: list[Chunk] = []
        self.refresh()

    @property
    def name(self) -> str:
        return "bm25"

    def refresh(self) -> None:
        try:
            from rank_bm25 import BM25Okapi
        except ImportError:  # pragma: no cover - base dependency
            log.error("rank-bm25 is not installed; sparse retrieval disabled")
            self._index = None
            return

        self._chunks = self._store.all_chunks()
        if not self._chunks:
            log.warning("BM25: store is empty, nothing to index")
            self._index = None
            return

        started = time.perf_counter()
        corpus = [tokenize(c.text) for c in self._chunks]
        self._index = BM25Okapi(corpus)
        log.info(
            "BM25 index built: %d chunks in %.0f ms",
            len(corpus),
            (time.perf_counter() - started) * 1000,
        )

    def search(self, query: str, k: int) -> list[ScoredChunk]:
        if self._index is None or not self._chunks:
            return []

        scores = np.asarray(self._index.get_scores(tokenize(query)), dtype=np.float32)
        if scores.size == 0:
            return []

        k = min(k, scores.size)
        top = np.argpartition(-scores, k - 1)[:k]
        top = top[np.argsort(-scores[top])]
        # A zero BM25 score means no query term appears at all. Returning
        # such a chunk would hand RRF a rank it has not earned, and that
        # rank would then compete with a genuine dense hit.
        return [(self._chunks[i], float(scores[i])) for i in top if scores[i] > 0.0]


class PostgresFTSRetriever:
    """Lexical retrieval delegated to Postgres.

    Requires a store implementing :class:`SupportsSparseSearch`. No
    in-process index, so nothing to rebuild and nothing held in memory:
    the GIN index over the generated ``tsvector`` column is maintained by
    the database as rows are written.
    """

    def __init__(self, store: VectorStore) -> None:
        if not isinstance(store, SupportsSparseSearch):
            raise TypeError(
                f"SPARSE_RETRIEVER=postgres_fts needs a store with full-text "
                f"search; '{getattr(store, 'kind', type(store).__name__)}' has "
                "none. Use SPARSE_RETRIEVER=bm25, or VECTOR_STORE=pgvector."
            )
        self._store = store

    @property
    def name(self) -> str:
        return "postgres_fts"

    def refresh(self) -> None:
        """No-op: Postgres maintains the index itself."""

    def search(self, query: str, k: int) -> list[ScoredChunk]:
        return self._store.search_sparse(query, k)


def make_sparse_retriever(store: VectorStore, kind: str | None = None) -> SparseRetriever:
    settings = get_settings()
    chosen = (kind or settings.sparse_retriever).strip().lower()
    if chosen == "postgres_fts":
        return PostgresFTSRetriever(store)
    return BM25Retriever(store)
