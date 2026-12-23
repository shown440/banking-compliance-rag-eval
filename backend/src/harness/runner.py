"""Evaluation orchestration.

Two modes, and the distinction is the single most useful operational fact
about this harness:

``retrieval_only``  No LLM call. Free, and fast enough to run on every
                    change. Retrieval quality is the **ceiling** on answer
                    quality — a passage never retrieved cannot be cited —
                    so measuring it first is both cheaper and more
                    informative than measuring answers.
``full``            Retrieval plus generation plus judging. One or two LLM
                    calls per question. Run before publishing a number,
                    not while tuning.

retrieval-only mode বিনামূল্যে চলে, আর retrieval-ই উত্তরের গুণমানের সর্বোচ্চ
সীমা — তাই টিউনিং করার সময় এটাই চালানো উচিত, প্রতিবার।

Every run records the configuration that produced it. A metric without its
conditions is not a result, and two runs are comparable only if what
differed between them is known.
"""

from __future__ import annotations

import math
import statistics
import time
import uuid

from src.common.logging import get_logger
from src.config import Settings, get_settings
from src.exceptions import CostGuardError
from src.harness.constants import EvalMode
from src.harness.golden import validate_golden
from src.harness.judge import (
    FaithfulnessJudge,
    aggregate_answers,
    answer_metric_scores,
    is_applicable,
)
from src.harness.metrics import (
    METRIC_FUNCTIONS,
    aggregate_retrieval,
    diagnose,
    first_relevant_rank,
    ids_of,
    ndcg_at_k,
    per_question_scores,
    recall_at_k,
    reciprocal_rank,
)
from src.harness.schemas import (
    EvalResult,
    GoldenQuestion,
    QuestionResult,
)
from src.harness.stats import bootstrap_all
from src.llm.client import LLMClient
from src.llm.cost import build_report, enforce_guard, estimate_run
from src.llm.model_loader import build_judge
from src.rag.generation.schemas import (
    Answer,
)
from src.rag.service import RAGPipeline

log = get_logger(__name__)


class Evaluator:
    """Runs a golden set through a pipeline and reports measured metrics."""

    def __init__(
        self,
        judge_client: LLMClient | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._judge_client = judge_client
        self._judge: FaithfulnessJudge | None = None

    @property
    def judge(self) -> FaithfulnessJudge:
        """The judge, built on first use.

        Lazily constructed so a retrieval-only evaluation never touches an
        LLM provider at all — not even to check reachability.
        """
        if self._judge is None:
            client = self._judge_client or build_judge(self.settings)
            self._judge = FaithfulnessJudge(client, self.settings)
        return self._judge

    # ── Retrieval-only ───────────────────────────────────────────────

    def evaluate_retrieval(
        self,
        pipeline: RAGPipeline,
        questions: list[GoldenQuestion],
        config_name: str = "current",
        *,
        validate: bool = True,
        document_level: bool = False,
    ) -> tuple[EvalResult, list[QuestionResult]]:
        """Measure retrieval. No LLM, no cost.

        ``document_level=True`` scores on DOCUMENT ids rather than chunk
        ids. Used by the ablation for any configuration that re-chunks the
        corpus, since chunk-level labels cannot resolve there.

        The projection is applied to BOTH sides — retrieved and relevant —
        which is the only way it stays a meaningful measure. The naive
        alternative, expanding the relevant set to every chunk of the right
        document, caps recall@k at k/|chunks in document| and so reports
        0.195 for a retriever that found the right document every single
        time. That is not a coarser metric, it is a broken one.

        দুই দিকেই projection করা হয় — retrieved আর relevant, দুটোকেই
        document id-তে নামানো হয়। শুধু relevant দিকটা বাড়িয়ে দিলে recall@k
        এর সর্বোচ্চ মানই k/(ডকুমেন্টের chunk সংখ্যা) হয়ে যায়, আর নিখুঁত
        retriever-ও 0.195 স্কোর করে। সেটা মাপ নয়, ভুল।
        """
        started = time.perf_counter()
        run_id = uuid.uuid4().hex[:16]

        validation = None
        if validate:
            validation = validate_golden(
                questions, pipeline.store.all_chunk_ids(), settings=self.settings
            )

        pairs: list[tuple[list[str], set[str]]] = []
        latencies: list[float] = []
        per_question: list[QuestionResult] = []

        _warm_up(pipeline, questions)

        for question in questions:
            # Retrieval is measured at the ceiling depth, not at
            # FINAL_TOP_K. Recall@10 is the upper bound on what reranking
            # could ever deliver, so measuring only the top 5 would hide
            # whether a failure is retrieval's fault or ranking's.
            call_start = time.perf_counter()
            retrieved = pipeline.retrieve(question.question, k=self.settings.eval_recall_ceiling_k)
            latencies.append((time.perf_counter() - call_start) * 1000)

            retrieved_ids, relevant = _score_ids(retrieved, question, document_level=document_level)
            pairs.append((retrieved_ids, relevant))

            per_question.append(
                QuestionResult(
                    qid=question.qid,
                    question=question.question,
                    category=question.category,
                    is_answerable=question.is_answerable,
                    retrieved_chunk_ids=retrieved_ids,
                    relevant_chunk_ids=question.relevant_chunk_ids,
                    recall_at_5=recall_at_k(retrieved_ids, relevant, 5),
                    reciprocal_rank=reciprocal_rank(retrieved_ids, relevant),
                    ndcg_at_5=ndcg_at_k(retrieved_ids, relevant, 5),
                    first_relevant_rank=first_relevant_rank(retrieved_ids, relevant),
                    latency_ms=round(latencies[-1], 2),
                    diagnosis=diagnose(
                        retrieved_ids,
                        relevant,
                        final_top_k=pipeline.final_top_k,
                        is_answerable=question.is_answerable,
                    ),
                )
            )

        scores = per_question_scores(pairs)
        result = EvalResult(
            run_id=run_id,
            config_name=config_name,
            mode=EvalMode.RETRIEVAL_ONLY,
            n_questions=len(questions),
            n_answerable=sum(1 for q in questions if q.is_answerable),
            n_unanswerable=sum(1 for q in questions if not q.is_answerable),
            retrieval=aggregate_retrieval(
                pairs, intervals=bootstrap_all(scores, settings=self.settings)
            ),
            mean_latency_ms=round(statistics.mean(latencies), 1) if latencies else 0.0,
            p95_latency_ms=_percentile(latencies, 95),
            config=pipeline.config_dict(),
            config_fingerprint=pipeline.config_fingerprint(),
            corpus_chunks=pipeline.chunk_count,
            golden_validation=validation,
            duration_seconds=round(time.perf_counter() - started, 2),
        )
        if validation and not validation.is_valid:
            result.warnings.append(
                f"{validation.missing_chunk_refs} golden chunk reference(s) do not "
                "resolve against this index — retrieval metrics are UNDERSTATED. "
                "Re-label or re-ingest before quoting these numbers."
            )
        return result, per_question

    # ── Full evaluation ──────────────────────────────────────────────

    def evaluate_full(
        self,
        pipeline: RAGPipeline,
        questions: list[GoldenQuestion],
        config_name: str = "current",
        *,
        judge_answers: bool = True,
        validate: bool = True,
    ) -> tuple[EvalResult, list[QuestionResult]]:
        """Retrieval plus answer quality. Costs inference per question."""
        started = time.perf_counter()
        run_id = uuid.uuid4().hex[:16]

        if pipeline.generator is None:
            raise RuntimeError("Full evaluation needs generation enabled on the pipeline.")

        judge_enabled = judge_answers and self.settings.judge_enabled

        # ── Cost guard, BEFORE the first billable call ──
        specs = [self.settings.generator_spec]
        if judge_enabled:
            specs.extend([self.settings.judge_spec] * self.settings.judge_samples)
        estimate = estimate_run(
            n_questions=len(questions),
            specs=specs,
            mean_prompt_chars=self.settings.max_context_chars // 2,
            settings=self.settings,
        )
        try:
            enforce_guard(estimate, self.settings)
        except CostGuardError:
            log.error(
                "Cost guard blocked this run: %d calls projected at $%.4f",
                estimate.calls,
                estimate.usd,
            )
            raise

        validation = None
        if validate:
            validation = validate_golden(
                questions, pipeline.store.all_chunk_ids(), settings=self.settings
            )

        pairs: list[tuple[list[str], set[str]]] = []
        latencies: list[float] = []
        rows: list[tuple[Answer, GoldenQuestion, float]] = []
        per_question: list[QuestionResult] = []

        _warm_up(pipeline, questions)

        for position, question in enumerate(questions, start=1):
            call_start = time.perf_counter()
            answer = pipeline.ask(question.question)
            latencies.append((time.perf_counter() - call_start) * 1000)

            retrieved_ids = ids_of(answer.retrieved)
            relevant = set(question.relevant_chunk_ids)
            pairs.append((retrieved_ids, relevant))

            faithfulness = self.judge.score_faithfulness(answer) if judge_enabled else float("nan")
            rows.append((answer, question, faithfulness))

            coverage = FaithfulnessJudge.score_coverage(answer, question)
            citation_accuracy = FaithfulnessJudge.score_citation_accuracy(answer, question)

            per_question.append(
                QuestionResult(
                    qid=question.qid,
                    question=question.question,
                    category=question.category,
                    is_answerable=question.is_answerable,
                    retrieved_chunk_ids=retrieved_ids,
                    relevant_chunk_ids=question.relevant_chunk_ids,
                    recall_at_5=recall_at_k(retrieved_ids, relevant, 5),
                    reciprocal_rank=reciprocal_rank(retrieved_ids, relevant),
                    ndcg_at_5=ndcg_at_k(retrieved_ids, relevant, 5),
                    first_relevant_rank=first_relevant_rank(retrieved_ids, relevant),
                    answer_text=answer.answer,
                    abstained=answer.abstained,
                    faithfulness=faithfulness if is_applicable(faithfulness) else None,
                    coverage=coverage if is_applicable(coverage) else None,
                    citation_accuracy=(
                        citation_accuracy if is_applicable(citation_accuracy) else None
                    ),
                    cited_chunk_ids=[c.chunk_id for c in answer.citations],
                    latency_ms=round(latencies[-1], 2),
                    diagnosis=diagnose(
                        retrieved_ids,
                        relevant,
                        final_top_k=pipeline.final_top_k,
                        abstained=answer.abstained,
                        is_answerable=question.is_answerable,
                    ),
                )
            )

            if position % 5 == 0 or position == len(questions):
                log.info("Evaluated %d/%d questions", position, len(questions))

        retrieval_scores = per_question_scores(pairs)
        answer_scores = answer_metric_scores(rows)
        intervals = bootstrap_all(retrieval_scores, settings=self.settings)
        answer_intervals = bootstrap_all(answer_scores, settings=self.settings)

        clients: list[object] = [pipeline.generator.client]
        if judge_enabled:
            clients.append(self.judge.client)

        result = EvalResult(
            run_id=run_id,
            config_name=config_name,
            mode=EvalMode.FULL,
            n_questions=len(questions),
            n_answerable=sum(1 for q in questions if q.is_answerable),
            n_unanswerable=sum(1 for q in questions if not q.is_answerable),
            retrieval=aggregate_retrieval(pairs, intervals=intervals),
            answers=aggregate_answers(
                rows,
                judge_label=self.judge.label if judge_enabled else "",
                judge_is_independent=self.settings.judge_is_independent,
                intervals=answer_intervals,
            ),
            mean_latency_ms=round(statistics.mean(latencies), 1) if latencies else 0.0,
            p95_latency_ms=_percentile(latencies, 95),
            cost=build_report(clients=clients, settings=self.settings),
            config=pipeline.config_dict(),
            config_fingerprint=pipeline.config_fingerprint(),
            corpus_chunks=pipeline.chunk_count,
            golden_validation=validation,
            duration_seconds=round(time.perf_counter() - started, 2),
        )

        # ── Caveats attached to the result itself ──
        # These travel with the numbers rather than living only in the
        # README, so a number cannot be quoted without its qualification.
        if judge_enabled and not self.settings.judge_is_independent:
            result.warnings.append(
                "Judge and generator are the same model — faithfulness is "
                "optimistic. A model prefers its own output. Set JUDGE_MODEL "
                "to a different model family for a defensible figure."
            )
        if validation and not validation.is_valid:
            result.warnings.append(
                f"{validation.missing_chunk_refs} golden chunk reference(s) do not "
                "resolve — retrieval and citation metrics are UNDERSTATED."
            )
        if result.answers and result.answers.unsupported_amount_rate > 0:
            result.warnings.append(
                f"{result.answers.unsupported_amount_rate:.0%} of answers contain a "
                "monetary figure absent from their retrieved context — a "
                "hallucinated threshold. This should be zero."
            )
        return result, per_question

    # ── Quality gate ─────────────────────────────────────────────────

    def check_gate(self, result: EvalResult) -> tuple[bool, list[str]]:
        """Compare a result against the configured minimum thresholds.

        Turns retrieval quality into a build gate rather than a vibe: with
        ``EVAL_GATE_ENABLED=true``, CI fails when recall or faithfulness
        regresses below the floor. That is the difference between knowing
        a system works and hoping it still does.

        gate চালু থাকলে recall কমে গেলে CI fail করে — "কাজ করছে বলে মনে হয়"
        আর "মেপে দেখেছি" এর পার্থক্যটা এখানেই।
        """
        s = self.settings
        if not s.eval_gate_enabled:
            return True, []

        failures: list[str] = []
        if result.retrieval.recall_at_5 < s.eval_gate_min_recall_at_5:
            failures.append(
                f"Recall@5 {result.retrieval.recall_at_5:.3f} is below the gate "
                f"({s.eval_gate_min_recall_at_5})"
            )
        if result.retrieval.mrr < s.eval_gate_min_mrr:
            failures.append(
                f"MRR {result.retrieval.mrr:.3f} is below the gate ({s.eval_gate_min_mrr})"
            )
        if result.answers:
            if result.answers.faithfulness < s.eval_gate_min_faithfulness:
                failures.append(
                    f"Faithfulness {result.answers.faithfulness:.3f} is below the "
                    f"gate ({s.eval_gate_min_faithfulness})"
                )
            if result.answers.citation_accuracy < s.eval_gate_min_citation_accuracy:
                failures.append(
                    f"Citation accuracy {result.answers.citation_accuracy:.3f} is "
                    f"below the gate ({s.eval_gate_min_citation_accuracy})"
                )
        return not failures, failures


def _score_ids(
    retrieved: list,
    question: GoldenQuestion,
    *,
    document_level: bool,
) -> tuple[list[str], set[str]]:
    """Return ``(retrieved_ids, relevant_ids)`` at the requested granularity.

    At chunk level this is the identity. At document level both sides are
    projected to document ids, with the retrieved list de-duplicated while
    preserving rank order — so "the right document at rank 2" stays rank 2
    rather than becoming rank 2-of-many-chunks-from-the-same-document.
    """
    if not document_level:
        return [item.chunk.chunk_id for item in retrieved], set(question.relevant_chunk_ids)

    # dict.fromkeys preserves first-occurrence order, which IS the ranking.
    retrieved_docs = list(dict.fromkeys(item.chunk.doc_id for item in retrieved))
    relevant_docs = set(question.relevant_doc_ids) or {
        chunk_id.split(":")[0] for chunk_id in question.relevant_chunk_ids
    }
    return retrieved_docs, relevant_docs


def per_question_metric_scores(pairs: list[tuple[list[str], set[str]]]) -> dict[str, list[float]]:
    """Re-exported for the ablation's significance tests.

    The ablation needs the unaggregated per-question scores to run a
    paired test, and it must compute them with exactly the same functions
    the means were computed from. Sharing ``METRIC_FUNCTIONS`` is what
    guarantees that.
    """
    return per_question_scores(pairs)


def _warm_up(pipeline: RAGPipeline, questions: list[GoldenQuestion]) -> None:
    """One untimed retrieval, before the measured loop begins.

    The embedding model and the cross-encoder are loaded lazily on first
    use, which takes seconds. Without this, that one-off cost lands inside
    the first question's measurement and drags the reported MEAN far above
    every individual latency — producing the impossible-looking result of
    a mean of 193 ms beside a p95 of 55 ms, which is how this was found.

    A latency figure that presents a cold start as steady-state
    performance is misleading, and this harness exists to avoid exactly
    that kind of quiet misreporting. The warm-up is untimed and its cost
    is excluded deliberately, which the README states.

    মডেল প্রথমবার ব্যবহারের সময় লোড হয়, তাতে কয়েক সেকেন্ড লাগে। সেটা
    প্রথম প্রশ্নের মাপের ভেতরে পড়ে গেলে mean অস্বাভাবিক বেড়ে যায় — তখন
    mean 193ms আর p95 55ms-এর মতো অসম্ভব ফল আসে। এভাবেই ভুলটা ধরা পড়েছে।
    """
    if not questions:
        return
    try:
        pipeline.retrieve(questions[0].question, k=1)
    except Exception as exc:  # a warm-up must never fail a run
        log.debug("Warm-up retrieval failed (continuing): %s", exc)


def _percentile(values: list[float], percentile: int) -> float:
    """Nearest-rank percentile. No interpolation, no SciPy.

    Nearest-rank is defined as the value at ``ceil(p/100 · n)``, 1-based —
    the smallest value at or above which ``p`` per cent of observations
    fall. Using ``int()`` instead of ``ceil()`` would pick the element
    below that rank and report a p95 that is really closer to a p93.

    p95 is reported alongside the mean because a mean hides the tail, and
    the tail is what a user actually experiences.
    """
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = math.ceil(len(ordered) * percentile / 100)
    index = min(max(rank - 1, 0), len(ordered) - 1)
    return round(ordered[index], 1)


__all__ = ["METRIC_FUNCTIONS", "Evaluator", "per_question_metric_scores"]
