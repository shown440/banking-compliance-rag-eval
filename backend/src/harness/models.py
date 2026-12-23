"""Golden labels, evaluation runs and ablation studies.

Persisting evaluation results is what separates "I measured it once" from
"I can show the trend". Three consequences, all of which the README leans on:

1. A metric regression becomes visible instead of anecdotal — two runs of
   the same ``config_fingerprint`` are directly comparable.
2. Every stored run carries the exact configuration that produced it, so a
   number can never be quoted without its conditions.
3. The golden set lives in the database with an edit history, not only in
   a JSONL file, so "who changed this label and when" is answerable. For a
   dataset that every published figure depends on, that matters.

The JSONL file remains the portable source of truth for version control;
the table is the operational copy. ``make golden-sync`` moves between them.

প্রতিটা eval run সংরক্ষিত — তাই কোনো সংখ্যা তার শর্ত ছাড়া উদ্ধৃত হয় না,
আর regression চোখে পড়ে।
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.config import get_settings
from src.database import Base, TimestampMixin

_SCHEMA = get_settings().postgres_schema_eval


class GoldenQuestion(TimestampMixin, Base):
    """One hand-labelled question. The ground truth everything rests on."""

    __tablename__ = "golden_questions"
    __table_args__ = (
        UniqueConstraint("qid", name="qid_unique"),
        # An answerable question with no labelled chunks is a labelling
        # mistake that silently drags recall toward zero: the metric
        # divides by the size of the relevant set. Caught by the database.
        CheckConstraint(
            "(is_answerable = false) OR (jsonb_array_length(relevant_chunk_ids) > 0)"
            " OR (jsonb_array_length(relevant_doc_ids) > 0)",
            name="answerable_needs_labels",
        ),
        CheckConstraint("difficulty IN ('easy', 'medium', 'hard')", name="difficulty_is_known"),
        Index("ix_golden_questions_category", "category"),
        Index("ix_golden_questions_answerable", "is_answerable"),
        {"schema": _SCHEMA},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    qid: Mapped[str] = mapped_column(String(40), nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    relevant_chunk_ids: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    relevant_doc_ids: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    expected_answer_points: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    #: False marks a deliberate abstention test. Roughly a fifth of the
    #: set, because without these the abstention rate is unmeasured and a
    #: system that always answers scores the same as one that knows when
    #: to stop.
    is_answerable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False, default="general")
    difficulty: Mapped[str] = mapped_column(String(10), nullable=False, default="medium")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    #: Who last touched the label, for the audit trail.
    labelled_by: Mapped[str | None] = mapped_column(String(254))
    #: Incremented on every edit, so a run can record which revision of
    #: the golden set it scored against.
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class AnswerFeedback(TimestampMixin, Base):
    """A reader's verdict on one answer, and the seed of a golden label.

    This is the only place in the system where the dataset grows from
    use rather than from authoring. The loop it closes:

        a user marks an answer wrong
            → the question, the answer and the exact passages it was
              given are captured, with the configuration fingerprint
            → a reviewer turns it into a golden question
            → the next evaluation measures whether the system still
              gets it wrong

    Without the middle step this would be a thumbs-down button. The
    review gate is what keeps it a dataset: an unreviewed label is worse
    than no label, because every metric would then rest on whatever a
    user felt about an answer.

    এটাই একমাত্র জায়গা যেখানে dataset ব্যবহার থেকে বাড়ে। কিন্তু review
    ছাড়া নয় — যাচাই না করা label থাকলে প্রতিটা metric ব্যবহারকারীর মেজাজের
    উপর দাঁড়াত।

    The retrieved chunk ids are stored because they are the *candidate*
    labels: a reviewer promoting this to a golden question starts from
    what retrieval actually returned rather than from a blank field.
    """

    __tablename__ = "answer_feedback"
    __table_args__ = (
        CheckConstraint("verdict IN ('helpful', 'wrong', 'incomplete')", name="verdict_is_known"),
        CheckConstraint(
            "status IN ('new', 'promoted', 'dismissed')",
            name="feedback_status_is_known",
        ),
        # The review queue is read by status, newest first.
        Index("ix_answer_feedback_status_time", "status", "created_at"),
        {"schema": _SCHEMA},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    #: The answer as shown. Stored verbatim: a later model upgrade must
    #: not silently rewrite the history of what was complained about.
    answer_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    verdict: Mapped[str] = mapped_column(String(20), nullable=False)
    #: Free-text, optional. The most useful field in practice and the one
    #: that cannot be inferred: *why* it was wrong.
    comment: Mapped[str] = mapped_column(Text, nullable=False, default="")
    #: What retrieval returned, in order — the candidate labels.
    retrieved_chunk_ids: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    #: What the answer cited, a subset of the above.
    cited_chunk_ids: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    #: Whether the system declined. A complaint about an abstention is a
    #: different defect from a complaint about an answer, and the
    #: over-abstention metric is measured separately.
    abstained: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    #: The retrieval configuration in force. Feedback about an answer
    #: produced under a configuration nobody runs any more is not
    #: actionable, and this is how that is visible.
    config_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    submitted_by: Mapped[str | None] = mapped_column(String(254))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="new")
    reviewed_by: Mapped[str | None] = mapped_column(String(254))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    #: Set when a reviewer promotes this into the golden set, so the
    #: provenance of a label is answerable: which complaint produced it.
    promoted_qid: Mapped[str | None] = mapped_column(String(40))


class EvalRun(TimestampMixin, Base):
    """One evaluation, with its configuration and its cost."""

    __tablename__ = "eval_runs"
    __table_args__ = (
        Index("ix_eval_runs_fingerprint_time", "config_fingerprint", "run_at"),
        Index("ix_eval_runs_config_name", "config_name"),
        CheckConstraint("n_questions >= 0", name="n_questions_non_negative"),
        {"schema": _SCHEMA},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    config_name: Mapped[str] = mapped_column(String(80), nullable=False, default="current")
    mode: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="completed")

    n_questions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    n_answerable: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    n_unanswerable: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # ── Retrieval metrics, flattened into columns ──
    # Denormalised deliberately: these are what the history table sorts,
    # filters and charts on, and a JSONB extraction in an ORDER BY cannot
    # use a plain index.
    recall_at_1: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    recall_at_3: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    recall_at_5: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    recall_at_10: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    precision_at_5: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    mrr: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    ndcg_at_5: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    hit_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    # ── Answer metrics (null on a retrieval-only run) ──
    faithfulness: Mapped[float | None] = mapped_column(Float)
    answer_coverage: Mapped[float | None] = mapped_column(Float)
    citation_accuracy: Mapped[float | None] = mapped_column(Float)
    citation_presence: Mapped[float | None] = mapped_column(Float)
    correct_abstention_rate: Mapped[float | None] = mapped_column(Float)
    over_abstention_rate: Mapped[float | None] = mapped_column(Float)
    unsupported_amount_rate: Mapped[float | None] = mapped_column(Float)

    mean_latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    p95_latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    # ── Provenance: what produced these numbers ──
    config_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    config_snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    generator_label: Mapped[str | None] = mapped_column(String(120))
    judge_label: Mapped[str | None] = mapped_column(String(120))
    #: False means the judge graded output from its own model — which
    #: inflates faithfulness and must be disclosed wherever the number is
    #: shown. Stored per run, because the setting can change between runs.
    judge_is_independent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    corpus_chunks: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    golden_revision_max: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    # ── Cost ──
    llm_calls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    estimated_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    #: Full metric payload including bootstrap confidence intervals, which
    #: are structured and not worth a column each.
    metrics_detail: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    warnings: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    duration_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    run_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    triggered_by: Mapped[str | None] = mapped_column(String(254))

    question_results: Mapped[list[EvalQuestionResult]] = relationship(
        back_populates="run", cascade="all, delete-orphan", passive_deletes=True
    )


class EvalQuestionResult(Base):
    """Per-question detail for one run.

    An aggregate says the system is weak. This says which five questions
    made it weak, and the ``diagnosis`` column says why in words — "the
    relevant chunk was never retrieved" versus "retrieved at rank 7" are
    different problems with different fixes.
    """

    __tablename__ = "eval_question_results"
    __table_args__ = (
        Index("ix_eval_question_results_run", "run_id"),
        Index("ix_eval_question_results_qid", "qid"),
        {"schema": _SCHEMA},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(f"{_SCHEMA}.eval_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    qid: Mapped[str] = mapped_column(String(40), nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False, default="general")
    is_answerable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    retrieved_chunk_ids: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    relevant_chunk_ids: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    cited_chunk_ids: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)

    recall_at_5: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    reciprocal_rank: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    ndcg_at_5: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    first_relevant_rank: Mapped[int | None] = mapped_column(Integer)

    answer_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    abstained: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    faithfulness: Mapped[float | None] = mapped_column(Float)
    coverage: Mapped[float | None] = mapped_column(Float)
    citation_accuracy_score: Mapped[float | None] = mapped_column(Float)
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    diagnosis: Mapped[str] = mapped_column(String(200), nullable=False, default="")

    run: Mapped[EvalRun] = relationship(back_populates="question_results")


class AblationStudy(TimestampMixin, Base):
    """A set of configurations compared on one golden set, one corpus."""

    __tablename__ = "ablation_studies"
    __table_args__ = ({"schema": _SCHEMA},)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    study_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    baseline_name: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    best_by_mrr: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    best_by_recall_at_5: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    n_questions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    corpus_documents: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    #: Conclusions derived from the numbers by code, never typed by hand,
    #: so the prose cannot drift away from the table it describes.
    findings: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    total_duration_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    estimated_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    run_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    triggered_by: Mapped[str | None] = mapped_column(String(254))

    entries: Mapped[list[AblationEntry]] = relationship(
        back_populates="study", cascade="all, delete-orphan", passive_deletes=True
    )


class AblationEntry(Base):
    """One configuration's row in a study, with its significance test."""

    __tablename__ = "ablation_entries"
    __table_args__ = (
        Index("ix_ablation_entries_study", "study_id"),
        {"schema": _SCHEMA},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    study_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey(f"{_SCHEMA}.ablation_studies.id", ondelete="CASCADE"),
        nullable=False,
    )
    config_name: Mapped[str] = mapped_column(String(80), nullable=False)
    config_snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    is_baseline: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    recall_at_1: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    recall_at_3: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    recall_at_5: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    recall_at_10: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    mrr: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    ndcg_at_5: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    precision_at_5: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    mean_latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    chunks_indexed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    index_build_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    #: True when this configuration re-chunks the corpus, so chunk-level
    #: labels no longer resolve and scoring fell back to document level.
    #: Declared rather than hidden: it makes the comparison coarser.
    document_level_scoring: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    deltas: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    #: Paired permutation test against the baseline, per metric, with
    #: p-value and effect size. Without this, a delta is just a delta.
    significance: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    intervals: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    study: Mapped[AblationStudy] = relationship(back_populates="entries")
