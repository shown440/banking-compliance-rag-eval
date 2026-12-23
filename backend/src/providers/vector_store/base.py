"""The vector-store contract.

A ``Protocol`` rather than an abstract base class, so an implementation
does not have to inherit anything — it just has to have the right methods.
That matters because one of the three implementations is backed by
Postgres, one by a Python list, and one by a third-party client whose own
base classes we do not control.

Why the abstraction exists at all, concretely:

* The **ablation study** builds one index per configuration. Six
  configurations against Postgres means six truncate-and-reload cycles
  dominated by I/O; against an in-memory store it is a matrix
  multiplication. The comparison is identical either way, so the fast
  path is the right one.
* The **test suite** must run with no database.
* **Swapping the vector database** — to Qdrant, Weaviate, OpenSearch —
  becomes one new class rather than a rewrite of the retrieval layer.

একটা Protocol থাকায় ablation দ্রুত in-memory store-এ চলে, টেস্টে DB লাগে না,
আর ভবিষ্যতে অন্য vector DB যোগ করা মানে শুধু একটা নতুন class।
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

import numpy as np

from src.rag.schemas import Chunk

#: A dense hit: the chunk and its similarity score, higher is better.
ScoredChunk = tuple[Chunk, float]


@runtime_checkable
class VectorStore(Protocol):
    """The only surface the retrieval layer is allowed to depend on."""

    def add(self, chunks: list[Chunk], vectors: np.ndarray) -> int:
        """Index chunks with their vectors. Returns the number written.

        Implementations must be idempotent on ``chunk_id``: re-ingesting
        the same corpus must not double the index. A duplicated chunk
        would also be counted twice by precision, quietly flattering the
        metrics.
        """
        ...

    def search_dense(self, query_vector: np.ndarray, k: int) -> list[ScoredChunk]:
        """Top ``k`` by vector similarity, best first."""
        ...

    def get(self, chunk_id: str) -> Chunk | None:
        """Fetch one chunk, or ``None``."""
        ...

    def all_chunks(self) -> list[Chunk]:
        """Every chunk. Used to build the in-process BM25 index."""
        ...

    def all_chunk_ids(self) -> set[str]:
        """Every chunk id.

        Separate from :meth:`all_chunks` because golden-set validation
        needs only the ids, and materialising the full text of a large
        corpus to check set membership is pure waste.
        """
        ...

    def count(self) -> int:
        """Number of indexed chunks."""
        ...

    def document_count(self) -> int:
        """Number of distinct documents represented."""
        ...

    def reset(self) -> None:
        """Remove everything. Destructive and intentional."""
        ...

    @property
    def kind(self) -> str:
        """Short identifier, recorded on every evaluation run."""
        ...


@runtime_checkable
class SupportsSparseSearch(Protocol):
    """Optional capability: the store can do lexical retrieval itself.

    Only the Postgres-backed store implements this, using a GIN index over
    a generated ``tsvector`` column. It is a capability rather than part of
    the main contract because the alternative — an in-process BM25 index —
    is a perfectly good sparse retriever for corpora of this size, and
    forcing every store to implement full-text search would be a tax paid
    for nothing.

    The trade-off, stated in the README: BM25 is rebuilt in memory on every
    ingestion, which is fine for thousands of chunks and wrong for
    millions. ``SPARSE_RETRIEVER=postgres_fts`` is the path that scales,
    and it exists so that claim is demonstrable rather than theoretical.
    """

    def search_sparse(self, query: str, k: int) -> list[ScoredChunk]:
        """Top ``k`` by lexical relevance, best first."""
        ...


class StoreStats:
    """Lightweight counters, surfaced on ``/health``."""

    __slots__ = ("chunks", "documents", "embedding_dim", "embedding_model", "kind")

    def __init__(
        self,
        chunks: int = 0,
        documents: int = 0,
        kind: str = "",
        embedding_model: str | None = None,
        embedding_dim: int | None = None,
    ) -> None:
        self.chunks = chunks
        self.documents = documents
        self.kind = kind
        self.embedding_model = embedding_model
        self.embedding_dim = embedding_dim

    def as_dict(self) -> dict[str, object]:
        return {
            "chunks": self.chunks,
            "documents": self.documents,
            "kind": self.kind,
            "embedding_model": self.embedding_model,
            "embedding_dim": self.embedding_dim,
        }
