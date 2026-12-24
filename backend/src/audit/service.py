"""The append-only, hash-chained audit trail.

Every consequential action is recorded: ingestion, every question asked,
every label edited, every evaluation run, every login. Each row stores the
SHA-256 of the row before it, so altering or deleting history breaks the
chain and ``clauselens audit verify`` names the first broken link.

**Claimed:** tamper-EVIDENT. An alteration is detectable.
**Not claimed:** tamper-PROOF. A party with write access to the database
could recompute the entire chain. Preventing that needs an external
notary, write-once storage, or periodic off-site anchoring of the head
hash. The README states this plainly, because overstating an audit
guarantee invites reliance the system cannot support — which is worse
than having no audit trail at all.

এটা tamper-evident, tamper-proof নয়। DB-তে write access থাকলে কেউ পুরো
chain আবার হিসাব করে নিতে পারে। README-তে ঠিক এটাই লেখা — বাড়িয়ে বলা
হয়নি, কারণ অডিট নিয়ে বাড়িয়ে বলা কোনো অডিট না থাকার চেয়েও খারাপ।
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from src.audit.chain import chain_hash, verify_chain
from src.audit.models import RESOURCE_ID_MAX_CHARS, AuditEvent
from src.common.clock import now
from src.common.logging import get_logger, request_id_var
from src.common.security.audit_schemas import AuditAction
from src.config import get_settings

log = get_logger(__name__)

#: Advisory-lock key for appending to the audit chain. Any fixed 64-bit
#: value works as long as every process uses the same one; this is the
#: first 63 bits of SHA-256("clauselens.rag_audit.audit_events"), kept as
#: a literal so a hashing-library change cannot silently move the lock.
_APPEND_LOCK_KEY = 6_142_585_173_366_280_193


class AuditService:
    """Writes and verifies the audit chain."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.settings = get_settings()

    # ── Writing ──────────────────────────────────────────────────────

    def record(
        self,
        action: AuditAction | str,
        *,
        actor_id: str | None = None,
        actor_email: str | None = None,
        actor_role: str | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        payload: dict[str, Any] | None = None,
        summary: str = "",
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> AuditEvent | None:
        """Append one event, linked to the current chain head.

        Returns ``None`` when auditing is disabled. The caller's
        transaction is NOT committed here: the audit row must commit with
        the action it describes, or the two can disagree — an audit entry
        for an ingestion that was rolled back is a false record.

        audit row আর সেই কাজটা একই transaction-এ commit হয় — নইলে rollback
        হওয়া কাজের জন্যও audit entry থেকে যেতে পারে, যা মিথ্যা রেকর্ড।
        """
        if not self.settings.audit_enabled:
            return None

        body = dict(payload or {})
        # The question text can itself be sensitive in some deployments,
        # so recording it is configurable rather than assumed.
        if not self.settings.audit_record_question_text:
            body.pop("question", None)

        # Truncated BEFORE hashing. A resource id is occasionally a
        # filesystem path that exceeds the column width, and a failed
        # audit INSERT would roll back the operation it was describing.
        # Truncating after hashing would instead leave a stored hash that
        # disagrees with the stored payload, breaking verification.
        if resource_id is not None and len(resource_id) > RESOURCE_ID_MAX_CHARS:
            # Keep the TAIL: for a path, the end is the informative part.
            resource_id = "…" + resource_id[-(RESOURCE_ID_MAX_CHARS - 1) :]

        occurred_at = now()
        # Serialise appends BEFORE reading the head. Two requests that
        # read the same chain head both link to it, and the trail forks:
        # each row verifies on its own while the chain as a whole does
        # not. It is not theoretical — two logins 0.2 ms apart produced
        # exactly that. The lock is transaction-scoped, so it is released
        # by the same commit that stores the row, and it is held in the
        # database rather than the process, which is what makes it
        # correct behind more than one replica.
        #
        # head পড়ার আগেই append serialise করা হয় — দুটো request একই head
        # পড়লে chain দুভাগ হয়ে যায়। lock transaction-এর সাথেই ছাড়া পায়,
        # আর DB-তে থাকায় একাধিক replica-র ক্ষেত্রেও ঠিক থাকে।
        self._lock_chain()
        previous_hash = self._head_hash()

        # Exactly these fields are hashed, in canonical form. Changing the
        # set would invalidate every existing row's hash, so this tuple is
        # effectively frozen once data exists.
        hashed_payload = {
            "action": str(action),
            "actor_email": actor_email,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "payload": body,
            "occurred_at": occurred_at.isoformat(),
        }
        row_hash = chain_hash(previous_hash, hashed_payload)

        event = AuditEvent(
            action=str(action),
            actor_id=actor_id,
            actor_email=actor_email,
            actor_role=actor_role,
            ip_address=ip_address,
            user_agent=(user_agent or "")[:300] or None,
            request_id=request_id_var.get(),
            resource_type=resource_type,
            resource_id=resource_id,
            payload=body,
            previous_hash=previous_hash,
            row_hash=row_hash,
            occurred_at=occurred_at,
            summary=summary[:2000],
        )
        self.session.add(event)
        # Flush, not commit: the id is needed now, the durability decision
        # belongs to the caller.
        self.session.flush()
        return event

    def _lock_chain(self) -> None:
        """Take the transaction-scoped append lock, on Postgres.

        ``pg_advisory_xact_lock`` blocks only other appenders and is
        released by commit or rollback, so a crashed request cannot leave
        the trail locked. SQLite — the unit-test dialect — has no such
        primitive and no concurrent writer, so the call is skipped rather
        than emulated: an emulation that is not the production path is a
        test that proves nothing.

        SQLite-তে concurrent writer নেই, তাই সেখানে lock লাগে না।
        """
        if self.session.bind is None or self.session.bind.dialect.name != "postgresql":
            return
        self.session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _APPEND_LOCK_KEY})

    def _head_hash(self) -> str | None:
        """Hash of the most recent row, or ``None`` for an empty chain."""
        return self.session.execute(
            select(AuditEvent.row_hash).order_by(AuditEvent.id.desc()).limit(1)
        ).scalar_one_or_none()

    # ── Verification ─────────────────────────────────────────────────

    def verify(self, limit: int | None = None) -> tuple[int, int | None, int | None]:
        """Recompute the chain.

        Returns ``(rows_checked, broken_index, broken_row_id)``, where the
        broken values are ``None`` when the chain verifies.

        Rows are read oldest-first, because the chain is only meaningful in
        insertion order. ``limit`` verifies the most recent N rows and is
        intended for a periodic spot check on a large trail; a full
        verification is what an audit actually requires.
        """
        query = select(AuditEvent).order_by(AuditEvent.id.asc())
        if limit:
            # Take the newest N, then restore ascending order: a chain
            # verified backwards is not verified.
            newest = (
                self.session.execute(select(AuditEvent).order_by(AuditEvent.id.desc()).limit(limit))
                .scalars()
                .all()
            )
            rows = list(reversed(newest))
        else:
            rows = list(self.session.execute(query).scalars().all())

        if not rows:
            return 0, None, None

        triples = [
            (
                row.previous_hash,
                {
                    "action": row.action,
                    "actor_email": row.actor_email,
                    "resource_type": row.resource_type,
                    "resource_id": row.resource_id,
                    "payload": dict(row.payload or {}),
                    "occurred_at": row.occurred_at.isoformat(),
                },
                row.row_hash,
            )
            for row in rows
        ]

        broken_index = verify_chain(triples)
        if broken_index is None:
            return len(rows), None, None

        log.error(
            "AUDIT CHAIN BROKEN at index %d (row id %d). History has been "
            "altered or deleted after the fact.",
            broken_index,
            rows[broken_index].id,
        )
        return len(rows), broken_index, rows[broken_index].id

    # ── Reading ──────────────────────────────────────────────────────

    def recent(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        action: str | None = None,
        actor_email: str | None = None,
    ) -> tuple[list[AuditEvent], int]:
        """A page of events, newest first, with the total count."""
        from sqlalchemy import func

        conditions = []
        if action:
            conditions.append(AuditEvent.action == action)
        if actor_email:
            conditions.append(AuditEvent.actor_email == actor_email)

        count_query = select(func.count()).select_from(AuditEvent)
        rows_query = select(AuditEvent).order_by(AuditEvent.id.desc())
        for condition in conditions:
            count_query = count_query.where(condition)
            rows_query = rows_query.where(condition)

        total = int(self.session.execute(count_query).scalar_one())
        rows = list(self.session.execute(rows_query.limit(limit).offset(offset)).scalars().all())
        return rows, total
