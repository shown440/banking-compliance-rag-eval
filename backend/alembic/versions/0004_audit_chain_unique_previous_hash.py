"""Make a forked audit chain unstorable.

Why: ``previous_hash`` had no constraint, so two concurrent appends that
read the same chain head both linked to it. The result is a FORK — every
row hashes correctly on its own, and the trail as a whole fails
verification, which is exactly the signature of tampering. It was
observed in practice: two logins 0.2 ms apart produced two rows claiming
the same predecessor.

The write path now takes a transaction advisory lock before reading the
head, which prevents the race. This constraint is the structural
guarantee behind it: with it in place a fork cannot be stored at all,
even by a future code path that forgets the lock. The losing writer gets
an integrity error and its action fails, which is the correct trade for a
financial audit trail — a failed login is recoverable, a trail that
cannot be verified is not.

NULL is excluded from a UNIQUE constraint in Postgres, so the genesis row
(``previous_hash IS NULL``) is not covered. A second genesis would mean
an empty table was written to twice concurrently, which the advisory lock
already prevents, and the verifier reports it as a broken first link.

কেন: দুটো append একসাথে একই chain head পড়লে trail দুভাগ হয়ে যেত — প্রতিটা
row আলাদাভাবে ঠিক, অথচ পুরোটা যাচাই করা যায় না। এখন write path-এ advisory
lock আছে, আর এই constraint সেটার কাঠামোগত নিশ্চয়তা: fork আর জমাই হতে
পারবে না।

Applying this needs an intact chain. The upgrade refuses to run on data
that already contains a fork, naming the rows, rather than failing inside
``CREATE UNIQUE INDEX`` with a message that explains nothing.

Revision ID: 0004
Revises: 0003
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SCHEMA = "rag_audit"
_TABLE = "audit_events"
_CONSTRAINT = "uq_audit_events_previous_hash"


def _assert_no_existing_fork() -> None:
    """Fail with a readable message if history already forked."""
    rows = (
        op.get_bind()
        .execute(
            sa.text(
                f"""
                SELECT previous_hash, count(*) AS n,
                       min(id) AS first_id, max(id) AS last_id
                  FROM {_SCHEMA}.{_TABLE}
                 WHERE previous_hash IS NOT NULL
                 GROUP BY previous_hash
                HAVING count(*) > 1
                 ORDER BY min(id)
                 LIMIT 5
                """
            )
        )
        .fetchall()
    )
    if not rows:
        return

    detail = "; ".join(
        f"{row.n} rows share predecessor {row.previous_hash[:12]}… "
        f"(ids {row.first_id}–{row.last_id})"
        for row in rows
    )
    raise RuntimeError(
        "The audit trail already contains a fork, so the uniqueness "
        f"constraint cannot be applied: {detail}. This is history, not a "
        "schema problem: run `clauselens audit verify` to see the full "
        "picture, then decide deliberately whether to archive the "
        "existing trail (export it, record why, and start a new chain) "
        "or to keep it unconstrained. Rewriting the hashes to make it "
        "verify again is the one thing not to do — that is indistinguishable "
        "from tampering."
    )


def upgrade() -> None:
    _assert_no_existing_fork()
    op.create_unique_constraint(_CONSTRAINT, _TABLE, ["previous_hash"], schema=_SCHEMA)


def downgrade() -> None:
    op.drop_constraint(_CONSTRAINT, _TABLE, schema=_SCHEMA, type_="unique")
