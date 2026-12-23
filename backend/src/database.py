"""Database: naming convention, declarative base, engine, session scope.

One module owns every database-wide concern, so there is exactly one
engine, one session factory and one set of constraint names in the
process. Per-domain modules declare their own tables against the ``Base``
defined here and never build an engine of their own.

একটাই engine, একটাই session factory, একটাই naming convention — পুরো
process-এ। প্রতিটা domain নিজের টেবিল এখানকার ``Base``-এর উপর বানায়।

Two conventions here pay for themselves repeatedly:

**Deterministic constraint names.** Without them Postgres invents names
like ``chunks_doc_id_fkey1`` and Alembic cannot generate a reliable
``downgrade``, because it does not know what the constraint was called.

**Database-maintained timestamps.** ``server_default=now()`` rather than a
Python default, so a row inserted by a migration or by hand in psql is
timestamped honestly instead of being NULL.

**Synchronous SQLAlchemy, deliberately** — see
``docs/adr/0004-synchronous-sqlalchemy.md``. The expensive work in this
service is embedding and cross-encoder reranking, which is CPU-bound.
FastAPI already runs ``def`` handlers in a worker thread, so a synchronous
session gives the same concurrency here while avoiding every async/sync
bridging hazard — most notably calling a blocking
``sentence-transformers`` forward pass inside an event loop, which stalls
every other request on the process.

সিঙ্ক্রোনাস বেছে নেওয়া হয়েছে কারণ এখানে ভারী কাজ CPU-bound (embedding,
rerank)। FastAPI এগুলো আলাদা thread-এ চালায়, তাই async দিয়ে বাড়তি লাভ নেই,
কিন্তু async-এর ঝুঁকি আছে।
"""

from __future__ import annotations

import uuid
from collections.abc import Generator, Iterator
from contextlib import contextmanager
from datetime import datetime

from sqlalchemy import DateTime, MetaData, create_engine, event, func, text
from sqlalchemy.dialects.postgresql import UUID as PgUUID  # noqa: N811
from sqlalchemy.engine import Engine
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    Session,
    mapped_column,
    sessionmaker,
)

from src.common.logging import get_logger
from src.config import get_settings

log = get_logger(__name__)

#: Deterministic names for every constraint and index.
#: ix = index, uq = unique, ck = check, fk = foreign key, pk = primary key.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_N_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class UUIDPrimaryKey:
    """UUID primary keys, generated in the database.

    Chosen over auto-incrementing integers for user-facing rows: a
    sequential id leaks how many users or documents exist, and it makes
    enumeration trivial. The audit table is the deliberate exception — see
    the note there.
    """

    id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )


class TimestampMixin:
    """``created_at`` / ``updated_at``, both UTC, both database-maintained.

    ``server_default=now()`` rather than a Python default, so a row
    inserted by a migration or by hand in psql is timestamped correctly
    instead of being NULL.
    """

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


# ── Engine, sessions and probes ──

_engine: Engine | None = None
_SessionFactory: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    """Process-wide engine, created on first use."""
    global _engine
    if _engine is not None:
        return _engine

    s = get_settings()
    _engine = create_engine(
        s.database_url,
        pool_size=s.db_pool_size,
        max_overflow=s.db_max_overflow,
        pool_timeout=s.db_pool_timeout_seconds,
        pool_recycle=s.db_pool_recycle_seconds,
        # Verifies a pooled connection before handing it out. Costs one
        # tiny round trip and removes the entire class of "stale
        # connection after the database restarted" failures.
        pool_pre_ping=True,
        echo=s.db_echo_sql,
        future=True,
    )

    @event.listens_for(_engine, "connect")
    def _on_connect(dbapi_connection, _record):
        """Per-connection session settings.

        ``statement_timeout`` is the important one: an analytical query
        over a large chunk table can otherwise hold a pooled connection
        indefinitely and starve the API. A query that exceeds the limit is
        a bug to fix, not a wait to endure.
        """
        with dbapi_connection.cursor() as cur:
            cur.execute(f"SET statement_timeout = {s.db_statement_timeout_ms}")
            cur.execute("SET timezone = 'UTC'")
            # HNSW search breadth: higher ef_search trades latency for
            # recall. Set per connection so a tuning change needs no index
            # rebuild.
            cur.execute(f"SET hnsw.ef_search = {s.pgvector_hnsw_ef_search}")
        dbapi_connection.commit()

    log.info("Database engine ready: %s", s.database_url_safe)
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    global _SessionFactory
    if _SessionFactory is None:
        _SessionFactory = sessionmaker(
            bind=get_engine(),
            autoflush=False,
            # Objects stay usable after commit. Without this, returning an
            # ORM object from a handler triggers a lazy reload against a
            # closed session — the classic DetachedInstanceError.
            expire_on_commit=False,
            class_=Session,
        )
    return _SessionFactory


@contextmanager
def session_scope() -> Iterator[Session]:
    """Transactional scope for scripts, the CLI and background work.

    Commits on success, rolls back on any exception. Used everywhere
    outside the HTTP layer so that no script has to remember to roll back.
    """
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_db_session() -> Generator[Session, None, None]:
    """FastAPI dependency: one session per request.

    The handler owns the transaction. Commit is explicit in the service
    layer, so a read-only endpoint never opens a write transaction and a
    multi-step write is one atomic unit rather than several.
    """
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def check_database() -> tuple[bool, str]:
    """Liveness probe for ``/health``. Never raises.

    Also verifies that the ``vector`` extension is installed, because a
    reachable database without pgvector fails later in a much more
    confusing way — the first similarity query dies on an unknown operator.
    """
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
            has_vector = conn.execute(
                text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
            ).scalar()
            if not has_vector:
                return False, (
                    "Connected, but the 'vector' extension is missing. "
                    "Run: CREATE EXTENSION vector;  (or use the provided "
                    "pgvector Docker image)"
                )
        return True, "ok"
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"


def dispose_engine() -> None:
    """Close every pooled connection. Called on shutdown and in tests."""
    global _engine, _SessionFactory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _SessionFactory = None
