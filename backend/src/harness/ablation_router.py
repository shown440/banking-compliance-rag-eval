"""Ablation endpoints.

Admin-only, because an ablation is the most expensive operation the system
offers: it builds one index per configuration and, in full mode, runs the
whole golden set against each. On a paid provider that multiplies the cost
of a single evaluation by the number of configurations.

ablation সবচেয়ে ব্যয়বহুল কাজ — প্রতিটা config-এর জন্য আলাদা index আর আলাদা
পুরো eval। তাই শুধু admin চালাতে পারে।
"""

from __future__ import annotations

from fastapi import APIRouter, Query
from sqlalchemy import select

from src.audit.service import AuditService
from src.auth.dependencies import RequireAdmin, RequireViewer
from src.common.dependencies import DbDep, SettingsDep
from src.common.security.audit_schemas import AuditAction
from src.exceptions import NotFoundError
from src.harness.ablation import DEFAULT_CONFIGS, run_ablation
from src.harness.golden import filter_questions
from src.harness.models import AblationEntry as EntryRow
from src.harness.models import AblationStudy as StudyRow
from src.harness.router import _golden_from_db_or_file
from src.harness.schemas import AblationRequest, AblationResponse, AblationStudy
from src.llm.dependencies import registry

router = APIRouter(prefix="/ablation", tags=["ablation"])


@router.get("/configs", summary="The configurations the default study compares")
def list_configs(user: RequireViewer) -> dict:
    """Describe the study, including why each configuration is in it.

    The rationale travels with the data so the results table explains
    itself rather than needing prose kept in sync by hand.
    """
    return {
        "configs": [
            {
                "name": config.name,
                "use_hybrid": config.use_hybrid,
                "use_rerank": config.use_rerank,
                "use_mmr": config.use_mmr,
                "chunking_strategy": str(config.chunking_strategy),
                "rationale": config.rationale,
                "is_baseline": index == 0,
            }
            for index, config in enumerate(DEFAULT_CONFIGS)
        ],
        "baseline": DEFAULT_CONFIGS[0].name,
        "note": (
            "Configurations that change the chunking strategy are scored at "
            "DOCUMENT level, because chunk ids are strategy-specific and "
            "chunk-level golden labels no longer resolve. Those rows are "
            "comparable with each other but not directly with the chunk-level "
            "rows, and each is flagged with document_level_scoring."
        ),
    }


@router.post(
    "/run",
    response_model=AblationResponse,
    summary="Compare retrieval configurations (admin only)",
)
def run(
    payload: AblationRequest,
    db: DbDep,
    settings: SettingsDep,
    user: RequireAdmin,
) -> AblationResponse:
    """Run the study and return the comparison with significance tests.

    The in-memory store is the default and is the right choice for
    validity as well as speed: it does exact nearest-neighbour search, so
    a measured difference between two configurations cannot be an artefact
    of an approximate index missing a true neighbour in one of them.
    """
    questions = filter_questions(_golden_from_db_or_file(db))

    configs = None
    if payload.config_names:
        wanted = set(payload.config_names)
        configs = tuple(c for c in DEFAULT_CONFIGS if c.name in wanted)
        if not configs:
            raise NotFoundError("Ablation configuration", ", ".join(payload.config_names))

    study = run_ablation(
        questions,
        configs=configs,
        store_kind=payload.store,
        mode=payload.mode,
        embedder=registry.embedder,
        settings=settings,
    )

    AuditService(db).record(
        AuditAction.ABLATION_RUN_COMPLETED,
        actor_id=str(user.id),
        actor_email=user.email,
        actor_role=user.role,
        resource_type="ablation_study",
        resource_id=study.study_id,
        payload={
            "configs": [e.config.name for e in study.entries],
            "best_by_mrr": study.best_by_mrr,
            "n_questions": study.n_questions,
            "mode": str(payload.mode),
        },
        summary=(
            f"Ablation over {len(study.entries)} configurations; best MRR: {study.best_by_mrr}"
        ),
    )

    if payload.persist:
        _persist_study(db, study, user.email)
    db.commit()
    return AblationResponse(study=study)


def _persist_study(db, study: AblationStudy, actor_email: str) -> None:
    row = StudyRow(
        study_id=study.study_id,
        baseline_name=study.baseline_name,
        best_by_mrr=study.best_by_mrr,
        best_by_recall_at_5=study.best_by_recall_at_5,
        n_questions=study.n_questions,
        corpus_documents=study.corpus_documents,
        findings=study.findings,
        total_duration_seconds=study.total_duration_seconds,
        estimated_usd=study.cost.estimated_usd,
        run_at=study.run_at,
        triggered_by=actor_email,
    )
    db.add(row)
    db.flush()

    for entry in study.entries:
        metrics = entry.result.retrieval
        db.add(
            EntryRow(
                study_id=row.id,
                config_name=entry.config.name,
                config_snapshot=entry.result.config,
                is_baseline=entry.is_baseline,
                recall_at_1=metrics.recall_at_1,
                recall_at_3=metrics.recall_at_3,
                recall_at_5=metrics.recall_at_5,
                recall_at_10=metrics.recall_at_10,
                mrr=metrics.mrr,
                ndcg_at_5=metrics.ndcg_at_5,
                precision_at_5=metrics.precision_at_5,
                mean_latency_ms=entry.result.mean_latency_ms,
                chunks_indexed=entry.chunks_indexed,
                index_build_seconds=entry.index_build_seconds,
                document_level_scoring=entry.document_level_scoring,
                deltas=entry.deltas,
                significance=[t.model_dump(mode="json") for t in entry.significance],
                intervals={
                    name: interval.model_dump(mode="json")
                    for name, interval in metrics.intervals.items()
                },
            )
        )


@router.get("/studies", summary="Past ablation studies")
def list_studies(
    db: DbDep,
    user: RequireViewer,
    limit: int = Query(default=20, ge=1, le=100),
) -> dict:
    rows = (
        db.execute(select(StudyRow).order_by(StudyRow.run_at.desc()).limit(limit)).scalars().all()
    )
    return {
        "items": [
            {
                "study_id": row.study_id,
                "baseline_name": row.baseline_name,
                "best_by_mrr": row.best_by_mrr,
                "best_by_recall_at_5": row.best_by_recall_at_5,
                "n_questions": row.n_questions,
                "corpus_documents": row.corpus_documents,
                "findings": row.findings,
                "total_duration_seconds": row.total_duration_seconds,
                "estimated_usd": row.estimated_usd,
                "run_at": row.run_at,
                "entry_count": len(row.entries),
            }
            for row in rows
        ]
    }


@router.get("/studies/{study_id}", summary="One study, with every configuration's row")
def get_study(study_id: str, db: DbDep, user: RequireViewer) -> dict:
    row = db.execute(select(StudyRow).where(StudyRow.study_id == study_id)).scalar_one_or_none()
    if row is None:
        raise NotFoundError("Ablation study", study_id)

    return {
        "study_id": row.study_id,
        "baseline_name": row.baseline_name,
        "best_by_mrr": row.best_by_mrr,
        "best_by_recall_at_5": row.best_by_recall_at_5,
        "n_questions": row.n_questions,
        "corpus_documents": row.corpus_documents,
        "findings": row.findings,
        "total_duration_seconds": row.total_duration_seconds,
        "estimated_usd": row.estimated_usd,
        "run_at": row.run_at,
        "entries": [
            {
                "config_name": entry.config_name,
                "is_baseline": entry.is_baseline,
                "config": entry.config_snapshot,
                "recall_at_1": entry.recall_at_1,
                "recall_at_3": entry.recall_at_3,
                "recall_at_5": entry.recall_at_5,
                "recall_at_10": entry.recall_at_10,
                "mrr": entry.mrr,
                "ndcg_at_5": entry.ndcg_at_5,
                "precision_at_5": entry.precision_at_5,
                "mean_latency_ms": entry.mean_latency_ms,
                "chunks_indexed": entry.chunks_indexed,
                "index_build_seconds": entry.index_build_seconds,
                "document_level_scoring": entry.document_level_scoring,
                "deltas": entry.deltas,
                "significance": entry.significance,
                "intervals": entry.intervals,
            }
            for entry in sorted(row.entries, key=lambda e: e.id)
        ],
    }
