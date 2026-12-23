"""Evaluation and golden-label endpoints.

Role boundaries here are deliberate and reflect cost and consequence:

``analyst``   may run **retrieval-only** evaluation. It is free.
``reviewer``  may run **full** evaluation (which spends inference) and may
              edit golden labels — the labels every published number
              depends on.
``admin``     may run ablations, which are the most expensive operation
              in the system.

role অনুসারে ভাগ করা হয়েছে খরচ আর প্রভাব দেখে: retrieval eval বিনামূল্যে,
full eval-এ inference খরচ হয়, আর golden label বদলালে প্রকাশিত প্রতিটা
সংখ্যার মানে বদলে যায়।
"""

from __future__ import annotations

from fastapi import APIRouter, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.audit.service import AuditService
from src.auth.dependencies import (
    RequireAnalyst,
    RequireReviewer,
    RequireViewer,
)
from src.common.dependencies import (
    DbDep,
    SettingsDep,
)
from src.common.schemas.pagination import (
    PageMeta,
)
from src.common.security.audit_schemas import AuditAction
from src.constants import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
from src.exceptions import NotFoundError
from src.harness.constants import EvalMode
from src.harness.golden import (
    GoldenComposition,
    filter_questions,
    load_golden,
    save_golden,
    summarise,
    validate_golden,
)
from src.harness.models import EvalRun as EvalRunRow
from src.harness.models import GoldenQuestion as GoldenRow
from src.harness.runner import Evaluator
from src.harness.schemas import (
    EvalRunSummary,
    EvaluateRequest,
    EvaluateResponse,
    GoldenQuestion,
    GoldenQuestionRequest,
    GoldenQuestionResponse,
    PagedEvalRuns,
    PagedGoldenQuestions,
)
from src.llm.dependencies import (
    registry,
)
from src.rag.dependencies import (
    PipelineDep,
)

router = APIRouter(prefix="/evaluation", tags=["evaluation"])


def _golden_from_db_or_file(db: DbDep) -> list[GoldenQuestion]:
    """Prefer the database copy, fall back to the JSONL file.

    The file is the portable source of truth in version control; the table
    is the operational copy with an edit history. A fresh clone has only
    the file, so the fallback is what makes the API work before any sync.
    """
    rows = db.execute(select(GoldenRow).order_by(GoldenRow.qid)).scalars().all()
    if rows:
        return [
            GoldenQuestion(
                qid=row.qid,
                question=row.question,
                relevant_chunk_ids=list(row.relevant_chunk_ids or []),
                relevant_doc_ids=list(row.relevant_doc_ids or []),
                expected_answer_points=list(row.expected_answer_points or []),
                is_answerable=row.is_answerable,
                category=row.category,
                difficulty=row.difficulty,
                notes=row.notes,
            )
            for row in rows
        ]
    return load_golden()


# ── Golden labels ─────────────────────────────────────────────────────


@router.get(
    "/golden",
    response_model=PagedGoldenQuestions,
    summary="List golden questions, with validation against the live index",
)
def list_golden(
    db: DbDep,
    pipeline: PipelineDep,
    settings: SettingsDep,
    user: RequireViewer,
    category: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    validate: bool = Query(default=True, description="Check ids against the index"),
) -> PagedGoldenQuestions:
    """Return labelled questions and, by default, whether they still resolve.

    The validation report is the important part. It catches the single
    most common evaluation bug in RAG work: a chunking-strategy change
    invalidates every chunk id, recall silently collapses, and it looks
    exactly like a retriever regression.
    """
    questions = _golden_from_db_or_file(db)
    filtered = filter_questions(questions, category=category)
    start = (page - 1) * page_size

    report = None
    if validate:
        report = validate_golden(questions, pipeline.store.all_chunk_ids(), settings=settings)

    return PagedGoldenQuestions(
        items=filtered[start : start + page_size],
        meta=PageMeta(
            total=len(filtered),
            page=page,
            page_size=page_size,
            total_pages=max((len(filtered) + page_size - 1) // page_size, 1),
        ),
        validation=report,
    )


def next_qid(db: Session) -> str:
    """The next free ``Qnnn``, allocated server-side.

    Server-side because two reviewers must not collide on one id: a
    duplicate qid is scored twice and weights that question double in
    every mean the harness reports.

    The file is consulted when the table is empty, since the JSONL set is
    the portable source of truth and the table may be a fresh copy of it.

    qid সার্ভারেই তৈরি — দুজন reviewer একই id দিলে সেই প্রশ্ন দুইবার গোনা
    হতো আর প্রতিটা গড়ে দ্বিগুণ ওজন পেত।
    """
    highest = db.execute(select(func.max(GoldenRow.qid))).scalar_one_or_none()
    if highest and highest[1:].isdigit():
        return f"Q{int(highest[1:]) + 1:03d}"

    existing = _golden_from_db_or_file(db)
    numbers = [int(q.qid[1:]) for q in existing if q.qid[1:].isdigit()]
    return f"Q{max(numbers, default=0) + 1:03d}"


@router.get("/golden/summary", summary="Composition of the golden dataset")
def golden_summary(db: DbDep, user: RequireViewer) -> GoldenComposition:
    return summarise(_golden_from_db_or_file(db))


@router.post(
    "/golden",
    response_model=GoldenQuestionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a golden question (reviewer only)",
)
def create_golden(
    payload: GoldenQuestionRequest,
    db: DbDep,
    pipeline: PipelineDep,
    user: RequireReviewer,
) -> GoldenQuestionResponse:
    """Add a labelled question, and report whether its ids resolve.

    The qid is generated server-side as the next free ``Qnnn``, so two
    reviewers cannot collide on one. A duplicate qid would be scored twice
    and weight that question double in every mean.
    """
    qid = next_qid(db)

    row = GoldenRow(
        qid=qid,
        question=payload.question,
        relevant_chunk_ids=payload.relevant_chunk_ids,
        relevant_doc_ids=payload.relevant_doc_ids
        or sorted({c.split(":")[0] for c in payload.relevant_chunk_ids}),
        expected_answer_points=payload.expected_answer_points,
        is_answerable=payload.is_answerable,
        category=payload.category,
        difficulty=payload.difficulty,
        notes=payload.notes,
        labelled_by=user.email,
        revision=1,
    )
    db.add(row)

    AuditService(db).record(
        AuditAction.GOLDEN_QUESTION_CREATED,
        actor_id=str(user.id),
        actor_email=user.email,
        actor_role=user.role,
        resource_type="golden_question",
        resource_id=qid,
        payload={"question": payload.question, "chunks": payload.relevant_chunk_ids},
        summary=f"Added golden question {qid}",
    )
    db.commit()

    known = pipeline.store.all_chunk_ids()
    return GoldenQuestionResponse(
        question=GoldenQuestion(
            qid=qid,
            question=payload.question,
            relevant_chunk_ids=payload.relevant_chunk_ids,
            relevant_doc_ids=row.relevant_doc_ids,
            expected_answer_points=payload.expected_answer_points,
            is_answerable=payload.is_answerable,
            category=payload.category,
            difficulty=payload.difficulty,
            notes=payload.notes,
        ),
        resolves_against_index=all(c in known for c in payload.relevant_chunk_ids),
    )


@router.put(
    "/golden/{qid}",
    response_model=GoldenQuestionResponse,
    summary="Update a golden question (reviewer only)",
)
def update_golden(
    qid: str,
    payload: GoldenQuestionRequest,
    db: DbDep,
    pipeline: PipelineDep,
    user: RequireReviewer,
) -> GoldenQuestionResponse:
    """Edit a label, bumping its revision.

    The revision is recorded on every evaluation run, so a metric change
    can be attributed to a label edit rather than being mistaken for a
    retrieval regression.
    """
    row = db.execute(select(GoldenRow).where(GoldenRow.qid == qid)).scalar_one_or_none()
    if row is None:
        raise NotFoundError("Golden question", qid)

    before = {
        "question": row.question,
        "relevant_chunk_ids": list(row.relevant_chunk_ids or []),
        "expected_answer_points": list(row.expected_answer_points or []),
        "is_answerable": row.is_answerable,
    }

    row.question = payload.question
    row.relevant_chunk_ids = payload.relevant_chunk_ids
    row.relevant_doc_ids = payload.relevant_doc_ids or sorted(
        {c.split(":")[0] for c in payload.relevant_chunk_ids}
    )
    row.expected_answer_points = payload.expected_answer_points
    row.is_answerable = payload.is_answerable
    row.category = payload.category
    row.difficulty = payload.difficulty
    row.notes = payload.notes
    row.labelled_by = user.email
    row.revision += 1

    AuditService(db).record(
        AuditAction.GOLDEN_QUESTION_UPDATED,
        actor_id=str(user.id),
        actor_email=user.email,
        actor_role=user.role,
        resource_type="golden_question",
        resource_id=qid,
        payload={"before": before, "revision": row.revision},
        summary=f"Updated golden question {qid} to revision {row.revision}",
    )
    db.commit()

    known = pipeline.store.all_chunk_ids()
    return GoldenQuestionResponse(
        question=GoldenQuestion(
            qid=row.qid,
            question=row.question,
            relevant_chunk_ids=list(row.relevant_chunk_ids),
            relevant_doc_ids=list(row.relevant_doc_ids),
            expected_answer_points=list(row.expected_answer_points),
            is_answerable=row.is_answerable,
            category=row.category,
            difficulty=row.difficulty,
            notes=row.notes,
        ),
        resolves_against_index=all(c in known for c in row.relevant_chunk_ids),
    )


@router.delete(
    "/golden/{qid}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a golden question (reviewer only)",
)
def delete_golden(qid: str, db: DbDep, user: RequireReviewer) -> None:
    row = db.execute(select(GoldenRow).where(GoldenRow.qid == qid)).scalar_one_or_none()
    if row is None:
        raise NotFoundError("Golden question", qid)
    db.delete(row)
    AuditService(db).record(
        AuditAction.GOLDEN_QUESTION_DELETED,
        actor_id=str(user.id),
        actor_email=user.email,
        actor_role=user.role,
        resource_type="golden_question",
        resource_id=qid,
        payload={"question": row.question},
        summary=f"Deleted golden question {qid}",
    )
    db.commit()


@router.post("/golden/sync", summary="Sync golden labels between the file and the table")
def sync_golden(
    db: DbDep,
    user: RequireReviewer,
    direction: str = Query(default="file_to_db", pattern="^(file_to_db|db_to_file)$"),
) -> dict:
    """Move labels between the JSONL file and the database.

    Both copies exist on purpose: the file is reviewable in a pull request
    and travels with the repository; the table carries an edit history and
    is what the API serves. This endpoint is the bridge, and the direction
    is explicit so a sync can never be accidentally destructive in the
    direction the caller did not intend.
    """
    if direction == "file_to_db":
        questions = load_golden()
        existing = {row.qid: row for row in db.execute(select(GoldenRow)).scalars().all()}
        created = 0
        updated = 0
        for question in questions:
            row = existing.get(question.qid)
            if row is None:
                db.add(
                    GoldenRow(
                        qid=question.qid,
                        question=question.question,
                        relevant_chunk_ids=question.relevant_chunk_ids,
                        relevant_doc_ids=question.relevant_doc_ids,
                        expected_answer_points=question.expected_answer_points,
                        is_answerable=question.is_answerable,
                        category=question.category,
                        difficulty=question.difficulty,
                        notes=question.notes,
                        labelled_by=user.email,
                    )
                )
                created += 1
            else:
                row.question = question.question
                row.relevant_chunk_ids = question.relevant_chunk_ids
                row.relevant_doc_ids = question.relevant_doc_ids
                row.expected_answer_points = question.expected_answer_points
                row.is_answerable = question.is_answerable
                row.category = question.category
                row.difficulty = question.difficulty
                row.notes = question.notes
                updated += 1
        db.commit()
        return {"direction": direction, "created": created, "updated": updated}

    questions = _golden_from_db_or_file(db)
    path = save_golden(questions)
    return {"direction": direction, "written": len(questions), "path": str(path)}


# ── Running an evaluation ─────────────────────────────────────────────


@router.post(
    "/run",
    response_model=EvaluateResponse,
    summary="Run the golden set",
)
def run_evaluation(
    payload: EvaluateRequest,
    db: DbDep,
    pipeline: PipelineDep,
    settings: SettingsDep,
    user: RequireAnalyst,
) -> EvaluateResponse:
    """Evaluate retrieval, or retrieval plus answer quality.

    ``retrieval_only`` needs the analyst role and costs nothing.
    ``full`` needs reviewer, because it spends inference per question and
    the cost guard is enforced before the first billable call.
    """
    from src.auth.constants import Role, role_at_least
    from src.exceptions import AuthorizationError

    if payload.mode is EvalMode.FULL and not role_at_least(user.role, Role.REVIEWER):
        raise AuthorizationError(required=str(Role.REVIEWER), actual=user.role)

    questions = filter_questions(
        _golden_from_db_or_file(db),
        category=payload.category,
        limit=payload.limit,
    )

    evaluator = Evaluator(judge_client=registry.judge_client, settings=settings)
    if payload.mode is EvalMode.FULL:
        result, per_question = evaluator.evaluate_full(pipeline, questions, payload.config_name)
    else:
        result, per_question = evaluator.evaluate_retrieval(
            pipeline, questions, payload.config_name
        )

    AuditService(db).record(
        AuditAction.EVAL_RUN_COMPLETED,
        actor_id=str(user.id),
        actor_email=user.email,
        actor_role=user.role,
        resource_type="eval_run",
        resource_id=result.run_id,
        payload={
            "mode": str(payload.mode),
            "n_questions": result.n_questions,
            "recall_at_5": result.retrieval.recall_at_5,
            "mrr": result.retrieval.mrr,
            "faithfulness": result.answers.faithfulness if result.answers else None,
            "estimated_usd": result.cost.estimated_usd,
            "config_fingerprint": result.config_fingerprint,
        },
        summary=(
            f"{payload.mode} evaluation on {result.n_questions} questions: "
            f"Recall@5 {result.retrieval.recall_at_5:.3f}, MRR {result.retrieval.mrr:.3f}"
        ),
    )

    if payload.persist and settings.eval_persist_runs:
        _persist_run(db, result, per_question, user.email)

    db.commit()
    return EvaluateResponse(result=result, per_question=per_question)


def _persist_run(db, result, per_question, actor_email: str) -> None:
    """Store a run and its per-question detail.

    Flattened metric columns, plus the full payload in JSONB. The columns
    are what the history view sorts and charts on; a JSONB extraction in
    an ORDER BY cannot use a plain index.
    """
    from src.harness.models import EvalQuestionResult as QuestionRow

    answers = result.answers
    row = EvalRunRow(
        run_id=result.run_id,
        config_name=result.config_name,
        mode=str(result.mode),
        status="completed",
        n_questions=result.n_questions,
        n_answerable=result.n_answerable,
        n_unanswerable=result.n_unanswerable,
        recall_at_1=result.retrieval.recall_at_1,
        recall_at_3=result.retrieval.recall_at_3,
        recall_at_5=result.retrieval.recall_at_5,
        recall_at_10=result.retrieval.recall_at_10,
        precision_at_5=result.retrieval.precision_at_5,
        mrr=result.retrieval.mrr,
        ndcg_at_5=result.retrieval.ndcg_at_5,
        hit_rate=result.retrieval.hit_rate,
        faithfulness=answers.faithfulness if answers else None,
        answer_coverage=answers.answer_coverage if answers else None,
        citation_accuracy=answers.citation_accuracy if answers else None,
        citation_presence=answers.citation_presence if answers else None,
        correct_abstention_rate=answers.correct_abstention_rate if answers else None,
        over_abstention_rate=answers.over_abstention_rate if answers else None,
        unsupported_amount_rate=answers.unsupported_amount_rate if answers else None,
        mean_latency_ms=result.mean_latency_ms,
        p95_latency_ms=result.p95_latency_ms,
        config_fingerprint=result.config_fingerprint,
        config_snapshot=result.config,
        generator_label=result.config.get("generator"),
        judge_label=answers.judge if answers else None,
        judge_is_independent=answers.judge_is_independent if answers else False,
        corpus_chunks=result.corpus_chunks,
        llm_calls=result.cost.llm_calls,
        estimated_usd=result.cost.estimated_usd,
        metrics_detail={
            "retrieval": result.retrieval.model_dump(mode="json"),
            "answers": answers.model_dump(mode="json") if answers else None,
        },
        warnings=result.warnings,
        duration_seconds=result.duration_seconds,
        run_at=result.run_at,
        triggered_by=actor_email,
    )
    db.add(row)
    db.flush()

    for item in per_question:
        db.add(
            QuestionRow(
                run_id=row.id,
                qid=item.qid,
                question=item.question,
                category=item.category,
                is_answerable=item.is_answerable,
                retrieved_chunk_ids=item.retrieved_chunk_ids,
                relevant_chunk_ids=item.relevant_chunk_ids,
                cited_chunk_ids=item.cited_chunk_ids,
                recall_at_5=item.recall_at_5,
                reciprocal_rank=item.reciprocal_rank,
                ndcg_at_5=item.ndcg_at_5,
                first_relevant_rank=item.first_relevant_rank,
                answer_text=item.answer_text,
                abstained=item.abstained,
                faithfulness=item.faithfulness,
                coverage=item.coverage,
                citation_accuracy_score=item.citation_accuracy,
                latency_ms=item.latency_ms,
                diagnosis=item.diagnosis,
            )
        )


@router.get(
    "/runs",
    response_model=PagedEvalRuns,
    summary="Evaluation history — makes a regression visible",
)
def list_runs(
    db: DbDep,
    user: RequireViewer,
    config_fingerprint: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
) -> PagedEvalRuns:
    """Past runs, newest first.

    Filtering by ``config_fingerprint`` is what makes two runs genuinely
    comparable: same configuration, different point in time, so a change
    in the numbers is a real change and not a different experiment.
    """
    count_query = select(func.count()).select_from(EvalRunRow)
    rows_query = select(EvalRunRow).order_by(EvalRunRow.run_at.desc())
    if config_fingerprint:
        count_query = count_query.where(EvalRunRow.config_fingerprint == config_fingerprint)
        rows_query = rows_query.where(EvalRunRow.config_fingerprint == config_fingerprint)

    total = int(db.execute(count_query).scalar_one())
    rows = db.execute(rows_query.limit(page_size).offset((page - 1) * page_size)).scalars().all()

    return PagedEvalRuns(
        items=[
            EvalRunSummary(
                run_id=row.run_id,
                config_name=row.config_name,
                mode=row.mode,  # type: ignore[arg-type]
                n_questions=row.n_questions,
                recall_at_5=row.recall_at_5,
                mrr=row.mrr,
                ndcg_at_5=row.ndcg_at_5,
                faithfulness=row.faithfulness,
                citation_accuracy=row.citation_accuracy,
                mean_latency_ms=row.mean_latency_ms,
                estimated_usd=row.estimated_usd,
                config_fingerprint=row.config_fingerprint,
                run_at=row.run_at,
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


@router.get("/runs/{run_id}", summary="One run, with per-question detail")
def get_run(run_id: str, db: DbDep, user: RequireViewer) -> dict:
    """Full detail for a run, including every question's diagnosis.

    The per-question view is what makes a weak aggregate actionable: it
    names the questions that dragged it down and says why in words.
    """
    row = db.execute(select(EvalRunRow).where(EvalRunRow.run_id == run_id)).scalar_one_or_none()
    if row is None:
        raise NotFoundError("Evaluation run", run_id)

    return {
        "run_id": row.run_id,
        "config_name": row.config_name,
        "mode": row.mode,
        "n_questions": row.n_questions,
        "n_answerable": row.n_answerable,
        "n_unanswerable": row.n_unanswerable,
        "metrics": row.metrics_detail,
        "config": row.config_snapshot,
        "config_fingerprint": row.config_fingerprint,
        "generator": row.generator_label,
        "judge": row.judge_label,
        "judge_is_independent": row.judge_is_independent,
        "mean_latency_ms": row.mean_latency_ms,
        "p95_latency_ms": row.p95_latency_ms,
        "llm_calls": row.llm_calls,
        "estimated_usd": row.estimated_usd,
        "warnings": row.warnings,
        "duration_seconds": row.duration_seconds,
        "run_at": row.run_at,
        "triggered_by": row.triggered_by,
        "per_question": [
            {
                "qid": q.qid,
                "question": q.question,
                "category": q.category,
                "is_answerable": q.is_answerable,
                "recall_at_5": q.recall_at_5,
                "reciprocal_rank": q.reciprocal_rank,
                "ndcg_at_5": q.ndcg_at_5,
                "first_relevant_rank": q.first_relevant_rank,
                "abstained": q.abstained,
                "faithfulness": q.faithfulness,
                "coverage": q.coverage,
                "citation_accuracy": q.citation_accuracy_score,
                "answer_text": q.answer_text,
                "cited_chunk_ids": q.cited_chunk_ids,
                "latency_ms": q.latency_ms,
                "diagnosis": q.diagnosis,
            }
            for q in sorted(row.question_results, key=lambda q: q.qid)
        ],
    }
