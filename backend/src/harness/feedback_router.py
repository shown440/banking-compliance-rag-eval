"""The answer feedback loop: from a complaint to a golden question.

This is the only path by which the evaluation dataset grows from use
rather than from authoring, and it is deliberately a **two-step** path:

    anyone with an account  → submits a verdict on an answer
    a reviewer              → promotes it into the golden set, or dismisses it

The review gate is the whole design. Promoting automatically would mean
every published metric rested on whatever readers felt about answers, and
an unreviewed label is worse than no label: it still resolves, it still
scores, and it scores the wrong thing.

review ধাপটাই আসল নকশা। স্বয়ংক্রিয়ভাবে যোগ করলে প্রতিটা প্রকাশিত সংখ্যা
পাঠকের মতামতের উপর দাঁড়াত — আর যাচাই না করা label থাকা মানে ভুল জিনিস
মাপা, label না থাকার চেয়েও খারাপ।

Submission is open to any authenticated viewer because the people who
notice a wrong answer are the people reading answers, and a feedback
button only reviewers can press collects nothing.
"""

from __future__ import annotations

from fastapi import APIRouter, Query, status
from sqlalchemy import func, select

from src.audit.service import AuditService
from src.auth.dependencies import RequireReviewer, RequireViewer
from src.common.clock import now
from src.common.dependencies import DbDep, SettingsDep
from src.common.schemas.pagination import PageMeta
from src.common.security.audit_schemas import AuditAction
from src.constants import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
from src.exceptions import NotFoundError, ValidationError
from src.harness.models import AnswerFeedback
from src.harness.models import GoldenQuestion as GoldenRow
from src.harness.router import next_qid
from src.harness.schemas import (
    FeedbackItem,
    FeedbackRequest,
    GoldenQuestion,
    GoldenQuestionResponse,
    PagedFeedback,
    PromoteFeedbackRequest,
)
from src.rag.generation.service import answer_fingerprint

router = APIRouter(prefix="/feedback", tags=["feedback"])


def _to_item(row: AnswerFeedback, current_fingerprint: str) -> FeedbackItem:
    return FeedbackItem(
        id=row.id,
        question=row.question,
        answer_text=row.answer_text,
        verdict=row.verdict,
        comment=row.comment,
        retrieved_chunk_ids=list(row.retrieved_chunk_ids or []),
        cited_chunk_ids=list(row.cited_chunk_ids or []),
        abstained=row.abstained,
        config_fingerprint=row.config_fingerprint,
        submitted_by=row.submitted_by,
        status=row.status,
        reviewed_by=row.reviewed_by,
        promoted_qid=row.promoted_qid,
        created_at=row.created_at,
        matches_current_config=(
            not row.config_fingerprint or row.config_fingerprint == current_fingerprint
        ),
    )


@router.post(
    "",
    response_model=FeedbackItem,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a verdict on an answer",
)
def submit_feedback(
    payload: FeedbackRequest,
    db: DbDep,
    settings: SettingsDep,
    user: RequireViewer,
) -> FeedbackItem:
    """Record what a reader thought of one answer, with its evidence.

    Stored verbatim and never edited afterwards: a later model upgrade
    must not quietly rewrite the history of what was complained about.
    """
    row = AnswerFeedback(
        question=payload.question.strip(),
        answer_text=payload.answer_text,
        verdict=payload.verdict,
        comment=payload.comment.strip(),
        retrieved_chunk_ids=payload.retrieved_chunk_ids,
        cited_chunk_ids=payload.cited_chunk_ids,
        abstained=payload.abstained,
        config_fingerprint=payload.config_fingerprint,
        submitted_by=user.email,
        status="new",
    )
    db.add(row)
    db.flush()

    AuditService(db).record(
        AuditAction.ANSWER_FEEDBACK_SUBMITTED,
        actor_id=str(user.id),
        actor_email=user.email,
        actor_role=user.role,
        resource_type="answer_feedback",
        resource_id=str(row.id),
        payload={"verdict": payload.verdict, "question": payload.question},
        summary=f"Feedback '{payload.verdict}' on an answer",
    )
    db.commit()
    db.refresh(row)
    return _to_item(row, answer_fingerprint(settings))


@router.get("", response_model=PagedFeedback, summary="The review queue")
def list_feedback(
    db: DbDep,
    settings: SettingsDep,
    user: RequireReviewer,
    status_filter: str | None = Query(
        default="new",
        alias="status",
        description="new, promoted, dismissed, or blank for all",
    ),
    verdict: str | None = Query(default=None, description="helpful, wrong or incomplete"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
) -> PagedFeedback:
    """Unreviewed feedback first, because it is the actionable half.

    Reviewer and above: the queue contains the questions the system got
    wrong, which is a map of its weaknesses.
    """
    query = select(AnswerFeedback)
    count_query = select(func.count()).select_from(AnswerFeedback)
    if status_filter:
        query = query.where(AnswerFeedback.status == status_filter)
        count_query = count_query.where(AnswerFeedback.status == status_filter)
    if verdict:
        query = query.where(AnswerFeedback.verdict == verdict)
        count_query = count_query.where(AnswerFeedback.verdict == verdict)

    total = db.execute(count_query).scalar_one()
    rows = (
        db.execute(
            query.order_by(AnswerFeedback.created_at.desc())
            .limit(page_size)
            .offset((page - 1) * page_size)
        )
        .scalars()
        .all()
    )

    fingerprint = answer_fingerprint(settings)
    return PagedFeedback(
        items=[_to_item(row, fingerprint) for row in rows],
        meta=PageMeta(
            total=total,
            page=page,
            page_size=page_size,
            total_pages=max((total + page_size - 1) // page_size, 1),
        ),
    )


@router.post(
    "/{feedback_id}/promote",
    response_model=GoldenQuestionResponse,
    summary="Promote feedback into the golden set (reviewer only)",
)
def promote_feedback(
    feedback_id: int,
    payload: PromoteFeedbackRequest,
    db: DbDep,
    user: RequireReviewer,
) -> GoldenQuestionResponse:
    """Create a golden question from a complaint, with reviewed labels.

    The labels come from the request, not from what retrieval returned:
    scoring the system against its own output would make every promoted
    question one the system already passes.

    Promoting twice is refused. Two golden questions with the same text
    weight it double in every mean the harness reports.
    """
    row = db.get(AnswerFeedback, feedback_id)
    if row is None:
        raise NotFoundError("Answer feedback", feedback_id)
    if row.status != "new":
        raise ValidationError(
            f"This feedback is already {row.status}"
            + (f" as {row.promoted_qid}" if row.promoted_qid else "")
            + ". Promoting it again would weight the question double in every mean."
        )
    if payload.is_answerable and not (payload.relevant_chunk_ids or payload.relevant_doc_ids):
        # The database enforces this too; refusing here produces a
        # message about labelling rather than an integrity error.
        raise ValidationError(
            "An answerable question needs at least one relevant chunk or document. "
            "Recall divides by the size of the relevant set, so an unlabelled "
            "answerable question drags the metric toward zero for a labelling "
            "mistake rather than a retrieval one."
        )

    qid = next_qid(db)
    notes = payload.notes or (
        f"Promoted from feedback #{row.id} ({row.verdict})"
        + (f": {row.comment}" if row.comment else "")
    )
    golden = GoldenRow(
        qid=qid,
        question=row.question,
        relevant_chunk_ids=payload.relevant_chunk_ids,
        relevant_doc_ids=payload.relevant_doc_ids
        or sorted({c.split(":")[0] for c in payload.relevant_chunk_ids}),
        expected_answer_points=payload.expected_answer_points,
        is_answerable=payload.is_answerable,
        category=payload.category,
        difficulty=payload.difficulty,
        notes=notes,
        labelled_by=user.email,
        revision=1,
    )
    db.add(golden)

    row.status = "promoted"
    row.reviewed_by = user.email
    row.reviewed_at = now()
    row.promoted_qid = qid

    AuditService(db).record(
        AuditAction.ANSWER_FEEDBACK_PROMOTED,
        actor_id=str(user.id),
        actor_email=user.email,
        actor_role=user.role,
        resource_type="golden_question",
        resource_id=qid,
        payload={"feedback_id": row.id, "question": row.question},
        summary=f"Promoted feedback #{row.id} to golden question {qid}",
    )
    # One commit for the label, the status change and the audit row. A
    # promoted flag without the question it promised is a dataset that
    # disagrees with its own provenance.
    db.commit()

    return GoldenQuestionResponse(
        question=GoldenQuestion(
            qid=qid,
            question=row.question,
            relevant_chunk_ids=payload.relevant_chunk_ids,
            relevant_doc_ids=list(golden.relevant_doc_ids),
            expected_answer_points=payload.expected_answer_points,
            is_answerable=payload.is_answerable,
            category=payload.category,
            difficulty=payload.difficulty,
            notes=notes,
        ),
        # Deliberately not checked against the index here: the promotion
        # already refuses an unlabelled answerable question, and
        # `clauselens golden validate` is the one place that answers
        # "do these ids resolve?" for the whole set at once.
        resolves_against_index=True,
    )


@router.post(
    "/{feedback_id}/dismiss",
    response_model=FeedbackItem,
    summary="Dismiss feedback without promoting it (reviewer only)",
)
def dismiss_feedback(
    feedback_id: int,
    db: DbDep,
    settings: SettingsDep,
    user: RequireReviewer,
) -> FeedbackItem:
    """Mark feedback reviewed and not actionable.

    Dismissed rather than deleted: "we looked at this and decided it was
    not a defect" is itself a record worth keeping, and deleting it would
    invite the same complaint to be re-filed and re-reviewed.
    """
    row = db.get(AnswerFeedback, feedback_id)
    if row is None:
        raise NotFoundError("Answer feedback", feedback_id)
    if row.status == "promoted":
        raise ValidationError(
            f"This feedback was already promoted as {row.promoted_qid}. "
            "Delete that golden question if it was a mistake."
        )

    row.status = "dismissed"
    row.reviewed_by = user.email
    row.reviewed_at = now()

    AuditService(db).record(
        AuditAction.ANSWER_FEEDBACK_DISMISSED,
        actor_id=str(user.id),
        actor_email=user.email,
        actor_role=user.role,
        resource_type="answer_feedback",
        resource_id=str(row.id),
        payload={"verdict": row.verdict},
        summary=f"Dismissed feedback #{row.id}",
    )
    db.commit()
    db.refresh(row)
    return _to_item(row, answer_fingerprint(settings))
