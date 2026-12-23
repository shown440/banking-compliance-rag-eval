"""Postgres + pgvector store — the production path.

Both retrieval signals live in one table, which is the point:

``chunks.embedding``    ``vector(N)`` with an HNSW index  → dense search
``chunks.text_search``  generated ``tsvector`` with GIN   → lexical search

One row, one transaction, one backup. A chunk cannot be present in the
lexical index and absent from the vector index, because they are columns
of the same row written by the same INSERT. With two separate stores that
inconsistency is possible, undetectable from outside, and shows up only as
unexplained recall loss.

**The dimension guard.** On first use this store reads the embedding model
recorded on existing rows. If it disagrees with the configured model, every
query is refused. This is not defensive padding — it is the one failure in
a RAG system that produces no error at all: cosine distance between
vectors from two different models returns a perfectly ordinary number, so
the system keeps answering, confidently, from noise.

এটাই সবচেয়ে বিপজ্জনক ভুল: দুই আলাদা মডেলের ভেক্টর তুলনা করলে কোনো error
আসে না, শুধু উত্তর ভুল হয়। তাই query করার আগেই আটকে দেওয়া হয়।
"""

from __future__ import annotations

from typing import Any, cast

import numpy as np
from sqlalchemy import delete, func, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import CursorResult
from sqlalchemy.orm import Session

from src.common.logging import get_logger
from src.config import get_settings
from src.corpus.models import Chunk as ChunkRow
from src.exceptions import DimensionMismatchError
from src.providers.vector_store.base import ScoredChunk
from src.rag.schemas import Chunk

log = get_logger(__name__)


def row_to_chunk(row: ChunkRow) -> Chunk:
    """Map an ORM row to the domain contract.

    Deliberately explicit rather than reflective. The pipeline must never
    receive an ORM object: a lazily-loaded relationship touched after the
    session closes raises ``DetachedInstanceError`` somewhere far from
    here, and an ORM object leaking into an API response can drag the
    whole object graph with it.
    """
    return Chunk(
        chunk_id=row.chunk_id,
        doc_id=row.doc_id,
        doc_title=row.doc_title,
        text=row.text,
        index=row.index,
        page=row.page,
        section=row.section,
        section_heading=row.section_heading,
        char_start=row.char_start,
        char_end=row.char_end,
        strategy=row.strategy,  # type: ignore[arg-type]
        content_sha256=row.content_sha256,
        metadata=dict(row.chunk_metadata or {}),
    )


class PgVectorStore:
    """Vector store backed by a Postgres table.

    Takes a live :class:`Session`. The caller owns the transaction, so an
    ingestion that writes documents, chunks and an audit row commits as
    one unit — a half-written index is worse than none, because its
    metrics look plausible.
    """

    def __init__(self, session: Session, *, strategy: str | None = None) -> None:
        self._session = session
        self._settings = get_settings()
        # Chunks from different strategies coexist in the table. Scoping
        # reads to one strategy is what lets the ablation compare chunking
        # approaches without the indexes contaminating each other.
        self._strategy = strategy or self._settings.chunking_strategy
        self._dimension_checked = False

    @property
    def kind(self) -> str:
        return "pgvector"

    # ── Safety ───────────────────────────────────────────────────────

    def _check_dimension(self) -> None:
        """Verify stored vectors came from the configured model. Once."""
        if self._dimension_checked:
            return

        row = self._session.execute(
            select(ChunkRow.embedding_model, ChunkRow.embedding_dim)
            .where(ChunkRow.embedding.is_not(None))
            .limit(1)
        ).first()

        if row is not None:
            stored_model, stored_dim = row
            configured_dim = self._settings.embedding_dim
            if stored_dim and stored_dim != configured_dim:
                raise DimensionMismatchError(configured_dim, stored_dim, stored_model or "unknown")
            if stored_model and stored_model != self._settings.embedding_model:
                # Same width, different model: still incomparable. Two
                # 384-dimensional models do not share a vector space.
                log.error(
                    "Index was built with embedding model '%s' but '%s' is "
                    "configured. Vectors from different models are not "
                    "comparable even at equal width. Run `make reindex`.",
                    stored_model,
                    self._settings.embedding_model,
                )
                raise DimensionMismatchError(
                    configured_dim, stored_dim or configured_dim, stored_model
                )

        self._dimension_checked = True

    # ── Writing ──────────────────────────────────────────────────────

    def add(self, chunks: list[Chunk], vectors: np.ndarray) -> int:
        """Upsert chunks and their vectors.

        ``ON CONFLICT DO UPDATE`` on the primary key, so re-ingesting an
        unchanged corpus is idempotent: the row count does not grow and
        precision is not quietly inflated by duplicates.
        """
        if not chunks:
            return 0
        if len(chunks) != vectors.shape[0]:
            raise ValueError(f"Chunk/vector count mismatch: {len(chunks)} vs {vectors.shape[0]}")
        if vectors.shape[1] != self._settings.embedding_dim:
            raise ValueError(
                f"Vectors are {vectors.shape[1]}-dimensional but EMBEDDING_DIM "
                f"is {self._settings.embedding_dim}."
            )

        payload = [
            {
                "chunk_id": chunk.chunk_id,
                "doc_id": chunk.doc_id,
                "doc_title": chunk.doc_title,
                "text": chunk.text,
                "index": chunk.index,
                "page": chunk.page,
                "section": chunk.section,
                "section_heading": chunk.section_heading,
                "char_start": chunk.char_start,
                "char_end": chunk.char_end,
                "char_count": chunk.char_count,
                "strategy": str(chunk.strategy),
                "content_sha256": chunk.content_sha256,
                "embedding": vector.tolist(),
                "embedding_model": self._settings.embedding_model,
                "embedding_dim": int(vectors.shape[1]),
                "chunk_metadata": chunk.metadata,
            }
            for chunk, vector in zip(chunks, vectors, strict=True)
        ]

        statement = pg_insert(ChunkRow).values(payload)
        statement = statement.on_conflict_do_update(
            index_elements=[ChunkRow.chunk_id],
            set_={
                "text": statement.excluded.text,
                "doc_title": statement.excluded.doc_title,
                "section": statement.excluded.section,
                "section_heading": statement.excluded.section_heading,
                "page": statement.excluded.page,
                "char_count": statement.excluded.char_count,
                "content_sha256": statement.excluded.content_sha256,
                "embedding": statement.excluded.embedding,
                "embedding_model": statement.excluded.embedding_model,
                "embedding_dim": statement.excluded.embedding_dim,
                "chunk_metadata": statement.excluded.chunk_metadata,
            },
        )
        self._session.execute(statement)
        self._session.flush()
        self._dimension_checked = False  # model may have changed
        return len(payload)

    # ── Dense retrieval ──────────────────────────────────────────────

    def search_dense(self, query_vector: np.ndarray, k: int) -> list[ScoredChunk]:
        """Approximate nearest neighbours via the HNSW index.

        ``<=>`` is pgvector's cosine-distance operator, and distance is
        converted to similarity so every store in this project returns the
        same orientation: higher is better. Mixing orientations between
        implementations would silently invert a ranking.
        """
        self._check_dimension()

        distance = ChunkRow.embedding.cosine_distance(query_vector.tolist())
        rows = self._session.execute(
            select(ChunkRow, distance.label("distance"))
            .where(ChunkRow.strategy == self._strategy)
            .where(ChunkRow.embedding.is_not(None))
            # Ordering by the indexed expression is what lets Postgres use
            # the HNSW index. Any wrapping arithmetic here would force a
            # sequential scan over the whole table.
            .order_by(distance)
            .limit(k)
        ).all()

        return [(row_to_chunk(row[0]), 1.0 - float(row[1])) for row in rows]

    # ── Sparse retrieval ─────────────────────────────────────────────

    def search_sparse(self, query: str, k: int) -> list[ScoredChunk]:
        """Lexical retrieval over the generated ``tsvector`` column.

        ``websearch_to_tsquery`` is used rather than ``plainto_tsquery``
        because it tolerates the punctuation that regulatory queries are
        full of — ``"Circular 26"``, ``§4.2(b)`` — instead of raising a
        syntax error on it.

        ``ts_rank_cd`` (cover density) rather than ``ts_rank``: it rewards
        query terms appearing close together, which is what distinguishes
        a passage genuinely about cash transaction reporting from one that
        happens to mention "cash" and "report" ten lines apart.

        This is the retrieval path that scales. The in-process BM25
        alternative is rebuilt in memory on every ingestion — fine for
        thousands of chunks, untenable for millions.
        """
        if not query.strip():
            return []

        tsquery = func.websearch_to_tsquery(self._settings.postgres_fts_language, query)
        rank = func.ts_rank_cd(ChunkRow.text_search, tsquery)

        rows = self._session.execute(
            select(ChunkRow, rank.label("rank"))
            .where(ChunkRow.strategy == self._strategy)
            .where(ChunkRow.text_search.op("@@")(tsquery))
            .order_by(rank.desc())
            .limit(k)
        ).all()

        return [(row_to_chunk(row[0]), float(row[1])) for row in rows]

    # ── Reading ──────────────────────────────────────────────────────

    def get(self, chunk_id: str) -> Chunk | None:
        row = self._session.get(ChunkRow, chunk_id)
        return None if row is None else row_to_chunk(row)

    def all_chunks(self) -> list[Chunk]:
        """Every chunk for the active strategy.

        Materialises the whole corpus, so it is used only to build the
        in-process BM25 index and by golden-set tooling. Ordinary
        retrieval never calls it.
        """
        rows = self._session.execute(
            select(ChunkRow)
            .where(ChunkRow.strategy == self._strategy)
            .order_by(ChunkRow.doc_id, ChunkRow.index)
        ).scalars()
        return [row_to_chunk(row) for row in rows]

    def all_chunk_ids(self) -> set[str]:
        rows = self._session.execute(
            select(ChunkRow.chunk_id).where(ChunkRow.strategy == self._strategy)
        ).scalars()
        return set(rows)

    def count(self) -> int:
        return int(
            self._session.execute(
                select(func.count())
                .select_from(ChunkRow)
                .where(ChunkRow.strategy == self._strategy)
            ).scalar_one()
        )

    def document_count(self) -> int:
        return int(
            self._session.execute(
                select(func.count(func.distinct(ChunkRow.doc_id))).where(
                    ChunkRow.strategy == self._strategy
                )
            ).scalar_one()
        )

    def count_all_strategies(self) -> dict[str, int]:
        """Chunk counts per strategy — shown in the corpus manager UI."""
        rows = self._session.execute(
            select(ChunkRow.strategy, func.count()).group_by(ChunkRow.strategy)
        ).all()
        return {str(strategy): int(total) for strategy, total in rows}

    # ── Destructive ──────────────────────────────────────────────────

    def reset(self) -> None:
        """Delete the chunks for the active strategy.

        Scoped to the strategy, not the table: resetting a ``section``
        index must not destroy a ``fixed`` index that an ablation run is
        using. Documents are left in place; they are re-chunked, not
        re-loaded.
        """
        # sqlalchemy.delete(ChunkRow) rather than ChunkRow.__table__.delete():
        # the ORM construct is typed, and the result it returns carries
        # rowcount. Reaching through __table__ returns a FromClause, whose
        # declared type has neither.
        result = cast(
            "CursorResult[Any]",
            self._session.execute(delete(ChunkRow).where(ChunkRow.strategy == self._strategy)),
        )
        deleted = result.rowcount
        self._session.flush()
        log.info("Reset: deleted %d chunks for strategy '%s'", deleted, self._strategy)

    def reset_all(self) -> None:
        """Delete every chunk, every strategy. Used by ``make reindex``."""
        self._session.execute(text(f"TRUNCATE TABLE {ChunkRow.__tablename__}"))
        self._session.flush()

    def set_strategy(self, strategy: str) -> None:
        """Point this store at a different chunking strategy."""
        self._strategy = strategy
        self._dimension_checked = False
