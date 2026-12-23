"""Audit trail endpoints.

``/audit/verify`` is the one an auditor actually cares about: it
recomputes the hash chain and reports whether history has been altered.
Admin-only, because the audit trail records who did what, and that is
itself sensitive.

/audit/verify চালালে পুরো hash chain আবার হিসাব হয় — ইতিহাস বদলানো হয়েছে
কি না সেটাই একজন auditor-এর আসল প্রশ্ন।
"""

from __future__ import annotations

from fastapi import APIRouter, Query

from src.audit.schemas import (
    AuditEventResponse,
    AuditVerifyResponse,
    PagedAuditEvents,
)
from src.audit.service import AuditService
from src.auth.dependencies import RequireAdmin
from src.common.clock import now
from src.common.dependencies import DbDep
from src.common.schemas.pagination import (
    PageMeta,
)
from src.common.security.audit_schemas import AuditAction
from src.constants import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/events", response_model=PagedAuditEvents, summary="Audit events, newest first")
def list_events(
    db: DbDep,
    user: RequireAdmin,
    action: str | None = Query(default=None, description="Filter by action"),
    actor_email: str | None = Query(default=None, description="Filter by actor"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
) -> PagedAuditEvents:
    service = AuditService(db)
    rows, total = service.recent(
        limit=page_size,
        offset=(page - 1) * page_size,
        action=action,
        actor_email=actor_email,
    )
    return PagedAuditEvents(
        items=[
            AuditEventResponse(
                id=row.id,
                action=row.action,
                actor_email=row.actor_email,
                actor_role=row.actor_role,
                resource_type=row.resource_type,
                resource_id=row.resource_id,
                payload=dict(row.payload or {}),
                row_hash=row.row_hash,
                previous_hash=row.previous_hash,
                occurred_at=row.occurred_at,
            )
            for row in rows
        ],
        meta=PageMeta(
            total=total,
            page=page,
            page_size=page_size,
            total_pages=max((total + page_size - 1) // page_size, 1),
        ),
    )


@router.get(
    "/verify",
    response_model=AuditVerifyResponse,
    summary="Recompute the hash chain and report tampering",
)
def verify(
    db: DbDep,
    user: RequireAdmin,
    limit: int | None = Query(
        default=None,
        ge=1,
        description="Verify only the most recent N rows. Omit for a full verification.",
    ),
) -> AuditVerifyResponse:
    """Recompute every link and name the first broken one.

    ``is_intact: false`` with a ``broken_at_index`` means a row was edited
    or deleted after it was written.

    What this proves and what it does not: the chain is tamper-EVIDENT, so
    an alteration is detectable. It is not tamper-PROOF — a party with
    write access to the database could recompute the whole chain. Making
    that impossible needs an external notary or append-only storage, and
    the README states this rather than implying more.
    """
    rows_checked, broken_index, broken_id = AuditService(db).verify(limit)
    return AuditVerifyResponse(
        rows_checked=rows_checked,
        is_intact=broken_index is None,
        broken_at_index=broken_index,
        broken_at_id=broken_id,
        verified_at=now(),
    )


@router.get("/actions", summary="Every recordable action")
def actions(user: RequireAdmin) -> dict:
    """The vocabulary of the audit trail.

    Effectively the list of questions the system can answer about its own
    history. Served so the UI's filter does not hardcode it.
    """
    return {"actions": [str(action) for action in AuditAction]}
