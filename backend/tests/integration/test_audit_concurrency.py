"""Two appends at the same instant must not fork the audit chain.

This is a regression test for a defect found in a live trail, not a
hypothetical: two logins 0.2 ms apart both read the same chain head and
both linked to it. Every row still hashed correctly on its own, and
``/audit/verify`` reported the trail as broken from that point on — the
same signal the system uses to announce tampering.

The fix is a transaction-scoped advisory lock taken before the head is
read, with a uniqueness constraint on ``previous_hash`` behind it so a
fork cannot be stored even if a future code path forgets the lock. Both
halves are exercised here, because the lock alone is a claim about
timing and the constraint alone is a claim about storage.

এই টেস্টটা সত্যিকারের একটা বাগের regression test: দুটো login একসাথে এসে
একই chain head পড়েছিল, ফলে trail দুভাগ হয়ে গিয়েছিল — আর সেটাই ঠিক সেই
সংকেত যা দিয়ে সিস্টেম tampering জানায়।
"""

from __future__ import annotations

import itertools
import threading
import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from src.audit.models import AuditEvent
from src.audit.service import AuditService
from src.common.security.audit_schemas import AuditAction
from src.database import check_database, get_session_factory

pytestmark = pytest.mark.integration

_database_ok, _detail = check_database()
requires_database = pytest.mark.skipif(
    not _database_ok,
    reason=f"No reachable database ({_detail}). Start one: docker compose up -d postgres",
)


def _append(marker: str, barrier: threading.Barrier, errors: list[BaseException]) -> None:
    """One appender, in its own session, released with the others."""
    factory = get_session_factory()
    session = factory()
    try:
        service = AuditService(session)
        # Every thread arrives here before any of them writes, so the
        # race is forced rather than hoped for.
        barrier.wait(timeout=30)
        service.record(
            AuditAction.LOGIN_SUCCEEDED,
            actor_email=f"concurrency-{marker}@example.com",
            summary=f"concurrency probe {marker}",
        )
        session.commit()
    except BaseException as exc:  # reported to the test thread, never swallowed
        session.rollback()
        errors.append(exc)
    finally:
        session.close()


@requires_database
def test_concurrent_appends_do_not_fork_the_chain() -> None:
    """Eight simultaneous appends leave one chain, not eight branches."""
    factory = get_session_factory()
    writers = 8
    barrier = threading.Barrier(writers)
    errors: list[BaseException] = []
    # A per-run marker: a previous run that failed mid-way must not be
    # mistaken for this run's rows.
    run = uuid.uuid4().hex[:8]

    threads = [
        threading.Thread(target=_append, args=(f"{run}-{n}", barrier, errors))
        for n in range(writers)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)

    assert errors == [], f"an append failed: {errors!r}"

    session = factory()
    try:
        rows = (
            session.query(AuditEvent)
            .filter(AuditEvent.summary.like(f"concurrency probe {run}-%"))
            .order_by(AuditEvent.id.asc())
            .all()
        )
        assert len(rows) == writers

        # Linkage: each probe row points at the row before it, and no two
        # rows claim the same predecessor.
        predecessors = [row.previous_hash for row in rows]
        assert len(set(predecessors)) == writers, "two rows share a predecessor — the chain forked"
        for earlier, later in itertools.pairwise(rows):
            assert later.previous_hash == earlier.row_hash

        # Clean up: this test writes real rows into a real trail. They are
        # removed in reverse order so the chain is left exactly as found.
        for row in reversed(rows):
            session.delete(row)
        session.commit()
    finally:
        session.close()


@requires_database
def test_a_fork_cannot_be_stored_even_without_the_lock() -> None:
    """The constraint, not the lock: a duplicate predecessor is rejected."""
    factory = get_session_factory()
    session = factory()
    try:
        service = AuditService(session)
        # Two rows, so the one being forked has a real predecessor. NULL
        # is excluded from a UNIQUE constraint in Postgres, so the
        # genesis row is deliberately not covered — stated here because a
        # test that quietly depends on that would hide it.
        service.record(
            AuditAction.LOGIN_SUCCEEDED,
            actor_email="fork-probe@example.com",
            summary="fork probe A",
        )
        session.commit()
        first = service.record(
            AuditAction.LOGIN_SUCCEEDED,
            actor_email="fork-probe@example.com",
            summary="fork probe A2",
        )
        assert first is not None and first.previous_hash is not None
        session.commit()

        # A second row claiming the same predecessor as `first` — exactly
        # what two unsynchronised appenders would produce.
        forged = AuditEvent(
            action=str(AuditAction.LOGIN_SUCCEEDED),
            actor_email="fork-probe@example.com",
            previous_hash=first.previous_hash,
            row_hash="f" * 64,
            occurred_at=first.occurred_at,
            payload={},
            summary="fork probe B",
        )
        session.add(forged)
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()
    finally:
        # Remove the probe row, newest first, so the trail is unchanged.
        cleanup = factory()
        try:
            for row in (
                cleanup.query(AuditEvent)
                .filter(AuditEvent.summary.like("fork probe %"))
                .order_by(AuditEvent.id.desc())
                .all()
            ):
                cleanup.delete(row)
            cleanup.commit()
        finally:
            cleanup.close()
        session.close()
