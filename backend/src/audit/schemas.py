"""Audit trail API contracts.

``AuditVerifyResponse`` reports the first broken link rather than a
boolean, because "the chain is invalid" is not actionable: an auditor
needs to know *where* it broke to tell tampering from a bug.

কোথায় ভেঙেছে সেটাই জরুরি — শুধু "ভেঙেছে" বললে tampering আর bug আলাদা করা যায় না।
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import Field

from src.common.schemas.base import _Response
from src.common.schemas.pagination import PageMeta


class AuditEventResponse(_Response):
    id: int
    action: str
    actor_email: str | None = None
    actor_role: str | None = None
    resource_type: str | None = None
    resource_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    row_hash: str
    previous_hash: str | None = None
    occurred_at: datetime


class PagedAuditEvents(_Response):
    items: list[AuditEventResponse]
    meta: PageMeta


class AuditVerifyResponse(_Response):
    """Result of recomputing the whole hash chain.

    ``is_intact=False`` with a ``broken_at_index`` is the single most
    important line an auditor reads: it means the history was altered
    after the fact, and it names where.
    """

    rows_checked: int
    is_intact: bool
    broken_at_index: int | None = None
    broken_at_id: int | None = None
    verified_at: datetime
