"""Add rag_eval.answer_feedback — the answer feedback loop.

Why: the golden set only grew by authoring. A reader who saw a wrong
answer had nowhere to put that information, so the single richest source
of hard questions — real use — was being discarded.

What this stores is the whole evidence of one complaint: the question, the
answer verbatim, what retrieval returned, what the answer cited, whether
it abstained, and the configuration fingerprint in force. A reviewer then
promotes it into ``golden_questions`` or dismisses it; the promoted qid is
recorded here, so "which complaint produced this label?" is answerable.

উত্তর ভুল হলে পাঠকের কাছে তা জানানোর জায়গা ছিল না — অথচ আসল ব্যবহারই
কঠিন প্রশ্নের সবচেয়ে ভালো উৎস। পুরো প্রমাণ এখানে জমা থাকে, আর reviewer
সেটাকে golden question-এ রূপ দেন।

The table is additive: no existing column, constraint or index changes,
so applying it cannot affect a running system, and ``downgrade`` drops
only what ``upgrade`` created.

Revision ID: 0003
Revises: 0002
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SCHEMA = "rag_eval"
_TABLE = "answer_feedback"


def upgrade() -> None:
    op.create_table(
        _TABLE,
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("answer_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("verdict", sa.String(length=20), nullable=False),
        sa.Column("comment", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "retrieved_chunk_ids",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column(
            "cited_chunk_ids",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        sa.Column("abstained", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("config_fingerprint", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("submitted_by", sa.String(length=254), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="new"),
        sa.Column("reviewed_by", sa.String(length=254), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("promoted_qid", sa.String(length=40), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        # Enforced by the database, not only by Pydantic: a row written by
        # a script or by psql must not be able to carry a verdict nothing
        # knows how to read.
        sa.CheckConstraint(
            "verdict IN ('helpful', 'wrong', 'incomplete')",
            name="verdict_is_known",
        ),
        sa.CheckConstraint(
            "status IN ('new', 'promoted', 'dismissed')",
            name="feedback_status_is_known",
        ),
        schema=_SCHEMA,
    )
    # The review queue reads by status, newest first. Without this index
    # that query is a sequential scan of every complaint ever filed.
    op.create_index(
        "ix_answer_feedback_status_time",
        _TABLE,
        ["status", "created_at"],
        schema=_SCHEMA,
    )


def downgrade() -> None:
    op.drop_index("ix_answer_feedback_status_time", table_name=_TABLE, schema=_SCHEMA)
    op.drop_table(_TABLE, schema=_SCHEMA)
