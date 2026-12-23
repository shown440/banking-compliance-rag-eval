"""Widen audit_events.resource_id from 80 to 256 characters.

Why: a ``resource_id`` is sometimes a filesystem path, and 80 characters
is not enough for one. The original width caused an audit INSERT to fail
with ``StringDataRightTruncation``, which rolled back the ingestion the
audit row was describing — an audit write must never be the thing that
aborts a legitimate operation.

Two changes ship together, and both are needed:

* this migration widens the column;
* ``services/audit.py`` truncates to the same width BEFORE computing the
  row hash. Truncating after hashing would store a hash that disagrees
  with the stored payload, which breaks chain verification and looks
  exactly like tampering.

Widening a varchar in PostgreSQL does not rewrite the table and takes
only a brief ACCESS EXCLUSIVE lock, so this is safe to apply online.

Revision ID: 0002
Revises: 0001
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SCHEMA = "rag_audit"


def upgrade() -> None:
    op.alter_column(
        "audit_events",
        "resource_id",
        existing_type=sa.String(length=80),
        type_=sa.String(length=256),
        existing_nullable=True,
        schema=_SCHEMA,
    )


def downgrade() -> None:
    # Narrowing would fail on any row already longer than 80 characters,
    # so existing values are truncated first. This is lossy by necessity:
    # a downgrade that silently errors is worse than one that says what
    # it discards, and the audit payload retains the full context.
    op.execute(
        f"UPDATE {_SCHEMA}.audit_events "
        "SET resource_id = left(resource_id, 80) "
        "WHERE length(resource_id) > 80"
    )
    op.alter_column(
        "audit_events",
        "resource_id",
        existing_type=sa.String(length=256),
        type_=sa.String(length=80),
        existing_nullable=True,
        schema=_SCHEMA,
    )
