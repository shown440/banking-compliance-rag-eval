"""Documents, chunks and ingestion runs.

The ``chunks`` table carries three representations of the same text, which
is the whole architecture in one row:

``text``        the passage a person reads and a model is given.
``embedding``   a pgvector column — dense, semantic, good at paraphrase.
``text_search`` a generated ``tsvector`` — sparse, lexical, good at exact
                tokens like "Circular 26" and "§4.2(b)".

Keeping all three in one row means hybrid retrieval is a single query
against a single table, with no cross-store consistency problem: a chunk
cannot exist in the lexical index but be missing from the vector index,
because they are columns of the same row, inserted in one transaction.

একই সারিতে text + dense vector + sparse tsvector — তাই hybrid retrieval
এক query-তেই হয়, আর দুই index কখনো আলাদা হয়ে যেতে পারে না।
"""

from __future__ import annotations

from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Computed,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.config import get_settings
from src.database import Base, TimestampMixin

_S = get_settings()
_SCHEMA = _S.postgres_schema_core
#: Dimension is fixed at migration time. Changing the embedding model
#: changes this number, which invalidates every stored vector — hence
#: ``make reindex`` and the explicit startup guard in the pgvector store.
_DIM = _S.embedding_dim
#: Text-search configuration. 'simple' avoids stemming, which on
#: regulatory text is sometimes preferable because defined terms should
#: not be conflated with their everyday stems.
_FTS_LANG = _S.postgres_fts_language


class Document(TimestampMixin, Base):
    """A source document, one row per ingested file."""

    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint("char_length(doc_id) = 12", name="doc_id_is_short_hash"),
        CheckConstraint("page_count >= 0", name="page_count_non_negative"),
        {"schema": _SCHEMA},
    )

    #: Deterministic 12-hex-char hash of the filename. Human-readable and
    #: stable across re-ingestion, which is what lets a hand-written
    #: golden label keep resolving.
    doc_id: Mapped[str] = mapped_column(String(12), primary_key=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    source_filename: Mapped[str] = mapped_column(String(300), nullable=False)
    source_path: Mapped[str] = mapped_column(Text, nullable=False)
    doc_format: Mapped[str] = mapped_column(String(10), nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    char_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    #: Content hash of the normalised body. Re-ingesting an unchanged file
    #: is detected here and skipped instead of duplicating every chunk.
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    #: True for the fabricated sample corpus. Surfaced in the UI banner so
    #: synthetic text can never be mistaken for real regulation.
    is_synthetic: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default="false"
    )
    doc_metadata: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    chunks: Mapped[list[Chunk]] = relationship(
        back_populates="document", cascade="all, delete-orphan", passive_deletes=True
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Document {self.doc_id} '{self.title}'>"


class Chunk(TimestampMixin, Base):
    """One retrievable passage, with both of its retrieval indexes."""

    __tablename__ = "chunks"
    __table_args__ = (
        UniqueConstraint("doc_id", "strategy", "index", name="chunk_position_unique"),
        CheckConstraint("index >= 0", name="index_non_negative"),
        CheckConstraint("strategy IN ('fixed', 'recursive', 'section')", name="strategy_is_known"),
        # Lexical retrieval index. GIN over the generated tsvector is what
        # makes `postgres_fts` sparse retrieval scale past the point where
        # rebuilding an in-process BM25 index stops being viable.
        Index("ix_chunks_text_search", "text_search", postgresql_using="gin"),
        # Dense retrieval index. HNSW rather than IVFFlat: it needs no
        # training pass, tolerates incremental inserts (every ingestion
        # adds rows), and gives better recall at the same latency.
        Index(
            "ix_chunks_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={
                "m": _S.pgvector_hnsw_m,
                "ef_construction": _S.pgvector_hnsw_ef_construction,
            },
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
        Index("ix_chunks_doc_strategy", "doc_id", "strategy"),
        Index("ix_chunks_content_hash", "content_sha256"),
        {"schema": _SCHEMA},
    )

    chunk_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    doc_id: Mapped[str] = mapped_column(
        String(12),
        ForeignKey(f"{_SCHEMA}.documents.doc_id", ondelete="CASCADE"),
        nullable=False,
    )
    #: Denormalised from the document. Retrieval returns chunks and must
    #: render a citation; joining to documents for every one of twenty
    #: candidates per query, on every query, buys nothing.
    doc_title: Mapped[str] = mapped_column(String(300), nullable=False)

    text: Mapped[str] = mapped_column(Text, nullable=False)
    index: Mapped[int] = mapped_column(Integer, nullable=False)
    page: Mapped[int | None] = mapped_column(Integer)
    section: Mapped[str | None] = mapped_column(String(60))
    section_heading: Mapped[str | None] = mapped_column(String(300))
    char_start: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    char_end: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    char_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    strategy: Mapped[str] = mapped_column(String(20), nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)

    #: Dense vector. L2-normalised on write, so cosine distance and inner
    #: product rank identically and the stored value is directly comparable.
    embedding: Mapped[list[float] | None] = mapped_column(Vector(_DIM))
    #: Which model produced ``embedding``. Checked at query time: comparing
    #: vectors from two different models returns a number but means
    #: nothing, and that is the failure this column exists to prevent.
    embedding_model: Mapped[str | None] = mapped_column(String(200))
    embedding_dim: Mapped[int | None] = mapped_column(Integer)

    #: Generated by Postgres, never written by the application — so it can
    #: never drift out of sync with ``text``.
    text_search: Mapped[str | None] = mapped_column(
        TSVECTOR,
        Computed(f"to_tsvector('{_FTS_LANG}', text)", persisted=True),
    )

    chunk_metadata: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    document: Mapped[Document] = relationship(back_populates="chunks")

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Chunk {self.chunk_id} §{self.section or '-'}>"


class IngestRun(TimestampMixin, Base):
    """One ingestion, recorded.

    Exists so "when did the index last change, and to what?" is answerable
    from the database. An index whose provenance is unknown cannot support
    a comparison between two evaluation runs — you would not know whether
    the corpus or the retriever changed.
    """

    __tablename__ = "ingest_runs"
    __table_args__ = (
        Index("ix_ingest_runs_started", "started_at"),
        {"schema": _SCHEMA},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    strategy: Mapped[str] = mapped_column(String(20), nullable=False)
    chunk_size: Mapped[int] = mapped_column(Integer, nullable=False)
    chunk_overlap: Mapped[int] = mapped_column(Integer, nullable=False)
    embedding_model: Mapped[str] = mapped_column(String(200), nullable=False)
    embedding_dim: Mapped[int] = mapped_column(Integer, nullable=False)
    documents_loaded: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    documents_skipped: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    chunks_created: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    chunks_reused: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    was_reset: Mapped[bool] = mapped_column(nullable=False, default=False)
    duration_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    triggered_by: Mapped[str | None] = mapped_column(String(254))
    warnings: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
