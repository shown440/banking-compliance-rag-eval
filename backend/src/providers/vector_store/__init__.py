"""Vector-store implementations and the factory that selects one.

    pgvector  Postgres. Default and production path. Shared across API
              replicas, transactional, included in the database backup,
              and the only store that can do lexical retrieval itself.
    memory    In-process exact search. Used by the ablation harness and
              the test suite, where exactness and speed both matter.
    chroma    File-based. Kept fully wired and tested so that "the vector
              store is pluggable" is a demonstrated claim, not a slogan.

``make_store`` is the single branch point. Nothing else in the codebase
names a concrete store class — which is what makes the store genuinely
replaceable rather than nominally so.

এটাই একমাত্র জায়গা যেখানে কোন store ব্যবহার হবে তা ঠিক হয়। বাকি কোথাও
কোনো নির্দিষ্ট store-এর নাম লেখা নেই।
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from src.config import get_settings
from src.exceptions import ConfigurationError
from src.providers.vector_store.base import (
    ScoredChunk,
    StoreStats,
    SupportsSparseSearch,
    VectorStore,
)
from src.providers.vector_store.memory import InMemoryStore

if TYPE_CHECKING:  # pragma: no cover
    from sqlalchemy.orm import Session

__all__ = [
    "InMemoryStore",
    "ScoredChunk",
    "StoreStats",
    "SupportsSparseSearch",
    "VectorStore",
    "make_store",
]


def make_store(
    kind: str | None = None,
    *,
    session: Session | None = None,
    strategy: str | None = None,
) -> VectorStore:
    """Build the configured store.

    ``session`` is required for ``pgvector`` and ignored by the others.
    Passing it explicitly rather than reaching for a global session keeps
    the transaction boundary in the caller's hands, which is what allows
    an ingestion to write documents, chunks and an audit row atomically.
    """
    settings = get_settings()
    chosen = (kind or settings.vector_store).strip().lower()

    if chosen == "memory":
        return InMemoryStore()

    if chosen == "pgvector":
        if session is None:
            raise ConfigurationError(
                "VECTOR_STORE=pgvector needs a database session. Pass "
                "session=... to make_store(), or use VECTOR_STORE=memory "
                "for a database-free run."
            )
        from src.providers.vector_store.pgvector import PgVectorStore

        return PgVectorStore(session, strategy=strategy)

    if chosen == "chroma":
        from src.providers.vector_store.chroma import ChromaStore

        return ChromaStore()

    raise ConfigurationError(f"Unknown VECTOR_STORE '{chosen}'. Valid: pgvector, memory, chroma.")
