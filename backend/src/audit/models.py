"""Append-only, hash-chained audit trail.

``row_hash = SHA256(previous_row_hash || canonical_json(payload))``

Each row therefore commits to the entire history before it. Deleting or
editing any earlier row changes every subsequent hash, and
``make verify-audit`` recomputes the chain and names the first broken link.

**What this is:** tamper-EVIDENT. An alteration is detectable.
**What this is not:** tamper-PROOF. Someone with write access to the
database could recompute the whole chain. Making that impossible requires
an external notary, write-once storage, or periodic off-site anchoring of
the head hash. The README says exactly this rather than implying more —
overstating an audit guarantee is worse than not having one, because it
invites reliance that the system cannot support.

এটা tamper-evident, tamper-proof নয়। ইতিহাস বদলালে ধরা পড়বে, কিন্তু
DB-তে write access থাকলে কেউ পুরো chain আবার হিসাব করে নিতে পারে।
README-তে এটাই লেখা — বাড়িয়ে বলা হয়নি।

A monotonic integer primary key is used here, unlike the user-facing
tables: ordering IS the data structure. A UUID would require a separate
sequence column to establish the chain order, which is strictly worse.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Index, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.config import get_settings
from src.database import Base

_SCHEMA = get_settings().postgres_schema_audit

#: Width of ``resource_id``. Shared with the service, which truncates to
#: this value BEFORE computing the row hash — truncating afterwards would
#: make the stored hash disagree with the stored payload and break the chain.
RESOURCE_ID_MAX_CHARS = 256


class AuditEvent(Base):
    """One recorded action. Never updated, never deleted by the application.

    There is no ``updated_at`` column and no ORM update path on purpose:
    an audit row that can be modified is not an audit row.
    """

    __tablename__ = "audit_events"
    __table_args__ = (
        Index("ix_audit_events_action_time", "action", "occurred_at"),
        Index("ix_audit_events_actor", "actor_email"),
        Index("ix_audit_events_resource", "resource_type", "resource_id"),
        # One row may claim a given predecessor, and only one. Two
        # concurrent appends that both read the same chain head would
        # otherwise store a FORK: every row internally valid, the trail
        # as a whole unverifiable. The append path takes a transaction
        # advisory lock so this is never reached; the constraint is what
        # makes a fork unstorable even if a future code path forgets.
        # Failing the action is the correct outcome here — a financial
        # audit trail that quietly forks is worse than a failed request.
        #
        # একই পূর্বসূরি দুবার দাবি করা যাবে না। দুটো append একসাথে একই
        # head পড়লে chain দুভাগ হয়ে যেত — তখন প্রতিটা row আলাদাভাবে ঠিক,
        # অথচ পুরো trail যাচাই করা যায় না।
        UniqueConstraint("previous_hash", name="uq_audit_events_previous_hash"),
        {"schema": _SCHEMA},
    )

    #: Sequence order IS the chain order. Do not change to a UUID.
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    action: Mapped[str] = mapped_column(String(50), nullable=False)

    actor_id: Mapped[str | None] = mapped_column(String(36))
    actor_email: Mapped[str | None] = mapped_column(String(254))
    actor_role: Mapped[str | None] = mapped_column(String(20))
    ip_address: Mapped[str | None] = mapped_column(INET)
    user_agent: Mapped[str | None] = mapped_column(String(300))
    #: Correlates an audit row with the application log lines from the
    #: same HTTP request.
    request_id: Mapped[str | None] = mapped_column(String(36))

    resource_type: Mapped[str | None] = mapped_column(String(40))
    #: 256 characters, because a resource id is sometimes a filesystem
    #: path. The service truncates to this width before hashing, so an
    #: over-long id can never make an audit INSERT fail — an audit write
    #: must not be the thing that aborts a legitimate operation.
    resource_id: Mapped[str | None] = mapped_column(String(RESOURCE_ID_MAX_CHARS))

    #: The event's details. Exactly these bytes are hashed, so the
    #: canonical JSON encoding in ``core.hashing`` must not change without
    #: a migration that re-chains — which is why that encoding is pinned
    #: with sorted keys and fixed separators.
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    previous_hash: Mapped[str | None] = mapped_column(String(64))
    row_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    #: Free-text summary for the UI, so a reader does not have to decode
    #: the payload to understand what happened.
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
