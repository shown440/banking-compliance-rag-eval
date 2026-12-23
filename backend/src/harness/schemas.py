"""Evaluation-harness contracts: questions, metrics, significance, ablation.

Everything the harness measures or reports is typed here, and three of
these models carry the project's central argument:

``ConfidenceInterval`` means no metric is ever reported as a bare number.
A point estimate from 51 questions invites a comparison the sample cannot
support; the interval shows how much of the difference is noise.

``SignificanceTest`` carries ``minimum_detectable_effect`` alongside the
p-value. A high p-value alone cannot distinguish "no effect" from "not
enough data to see one" — the MDE is what separates them, and on this
corpus it is the number that proves the benchmark is saturated.

``AblationConfig`` is frozen: a configuration that could mutate between
being run and being reported would make the whole table unfalsifiable.

কোনো সংখ্যাই একা আসে না — সাথে confidence interval থাকে। আর p-value-র পাশে
MDE থাকে, কারণ "কোনো পার্থক্য নেই" আর "পার্থক্য মাপার মতো ডেটা নেই" এক নয়।
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator

from src.common.clock import now
from src.common.schemas.base import _Request, _Response
from src.common.schemas.pagination import PageMeta
from src.constants import MAX_QUESTION_CHARS, MIN_QUESTION_CHARS
from src.harness.constants import EvalMode
from src.rag.constants import ChunkingStrategy
from src.rag.schemas import _Frozen


class GoldenQuestion(BaseModel):
    """One hand-labelled evaluation item — the ground truth.

    The most valuable and least glamorous artefact in the repository.
    Everything the harness reports is only as good as these labels, which
    is why ``validate_golden`` exists and why wrong labels are called out
    in the troubleshooting table as the first thing to suspect.

    ``is_answerable=False`` items are the abstention tests: questions the
    corpus deliberately cannot answer. Without them, a system that always
    answers scores the same as one that knows when to stop.
    """

    model_config = ConfigDict(extra="forbid")

    qid: str
    question: str
    relevant_chunk_ids: list[str] = Field(default_factory=list)
    relevant_doc_ids: list[str] = Field(default_factory=list)
    #: Exact figures or defined terms a correct answer must contain.
    #: Written as exact strings because coverage scoring is a deterministic
    #: substring check — free, reproducible, and paraphrase-blind, which is
    #: a trade-off the README states rather than hides.
    expected_answer_points: list[str] = Field(default_factory=list)
    is_answerable: bool = True
    category: str = "general"
    difficulty: str = "medium"
    notes: str = ""

    @field_validator("qid")
    @classmethod
    def _qid_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("qid must not be blank — it is the label's primary key")
        return v.strip()

    @field_validator("relevant_chunk_ids", "relevant_doc_ids")
    @classmethod
    def _dedupe(cls, v: list[str]) -> list[str]:
        """Duplicates would inflate recall's denominator."""
        return list(dict.fromkeys(v))


class GoldenValidationIssue(BaseModel):
    qid: str
    missing_chunk_ids: list[str] = Field(default_factory=list)
    missing_doc_ids: list[str] = Field(default_factory=list)
    problem: str = ""


class GoldenValidationReport(BaseModel):
    """Does the golden set still line up with what is actually indexed?

    Catches the single most common evaluation bug in RAG work: changing the
    chunking strategy changes every chunk id, so labels stop resolving,
    recall silently drops to zero, and the natural conclusion is that the
    retriever broke. It did not — the labels did.
    """

    total_questions: int
    answerable: int
    unanswerable: int
    unanswerable_ratio: float
    questions_with_missing_chunks: int
    missing_chunk_refs: int
    issues: list[GoldenValidationIssue] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    is_valid: bool


class ConfidenceInterval(BaseModel):
    """A bootstrap 95% interval around a metric.

    Reported next to every mean, because a point estimate on 40 questions
    is not a result. "MRR 0.71 vs 0.68" is indistinguishable from noise
    until you know the intervals overlap — and most RAG write-ups never
    check. This is the field that makes the harness honest.

    একটা সংখ্যা একা কিছু প্রমাণ করে না। 40টা প্রশ্নে 0.71 আর 0.68-এর
    পার্থক্য noise কি না, সেটা interval ছাড়া বলা যায় না।
    """

    model_config = ConfigDict(extra="forbid")

    mean: float
    lower: float
    upper: float
    level: float = 0.95
    n: int = 0

    @computed_field  # type: ignore[prop-decorator]
    @property
    def half_width(self) -> float:
        return round((self.upper - self.lower) / 2, 4)

    def __str__(self) -> str:
        return f"{self.mean:.3f} [{self.lower:.3f}, {self.upper:.3f}]"


class RetrievalMetrics(BaseModel):
    """Standard information-retrieval measures, all implemented from scratch.

    Each answers a different question, which is why all of them are
    reported rather than one headline number:

    ``recall@k``      did we find the material at all? This is the hard
                      ceiling on answer quality — a chunk never retrieved
                      cannot be cited, however good the model is.
    ``precision@5``   how much of the model's context window is wasted?
    ``mrr``           how far down the list is the first good passage?
    ``ndcg@5``        how close is our ordering to the ideal ordering?
                      Rewards putting the best passage first, which recall
                      is blind to and which matters because models weight
                      earlier context more heavily.
    ``hit_rate``      the share of questions with at least one hit.
    """

    model_config = ConfigDict(extra="forbid")

    recall_at_1: float = 0.0
    recall_at_3: float = 0.0
    recall_at_5: float = 0.0
    recall_at_10: float = 0.0
    precision_at_5: float = 0.0
    mrr: float = 0.0
    ndcg_at_5: float = 0.0
    ndcg_at_10: float = 0.0
    hit_rate: float = 0.0
    #: Bootstrap intervals, keyed by the metric names above.
    intervals: dict[str, ConfidenceInterval] = Field(default_factory=dict)


class AnswerMetrics(BaseModel):
    """Answer-quality measures.

    Two are exact and two are estimates, and the distinction is stated
    rather than blurred:

    ``citation_accuracy`` and ``citation_presence`` are set-membership
    arithmetic against the golden labels. No model is involved. Trust them.

    ``faithfulness`` is LLM-as-judge. The judge shares blind spots with the
    generator — mitigated here by configuring a different model family —
    so it is a useful RELATIVE signal between configurations, not an
    absolute truth. The README says this out loud.

    ``answer_coverage`` is deterministic substring matching against the
    expected key points: free and reproducible, but paraphrase-blind.
    """

    model_config = ConfigDict(extra="forbid")

    faithfulness: float = 0.0
    answer_coverage: float = 0.0
    citation_accuracy: float = 0.0
    citation_presence: float = 0.0
    correct_abstention_rate: float = 0.0
    #: Share of answerable questions the system wrongly declined. The
    #: cost of being cautious, reported alongside the benefit.
    over_abstention_rate: float = 0.0
    #: Answers containing a monetary figure absent from their context.
    #: Should be exactly zero; anything else is a hallucinated threshold.
    unsupported_amount_rate: float = 0.0
    judge: str = ""
    judge_is_independent: bool = False
    intervals: dict[str, ConfidenceInterval] = Field(default_factory=dict)


class CostReport(BaseModel):
    """What a run actually cost. Zero on a local provider, and says so."""

    model_config = ConfigDict(extra="forbid")

    llm_calls: int = 0
    prompt_tokens_estimated: int = 0
    completion_tokens_estimated: int = 0
    estimated_usd: float = 0.0
    is_zero_cost: bool = True
    provider: str = ""


class EvalResult(BaseModel):
    """One evaluation run, with everything needed to reproduce it.

    The ``config`` snapshot is not decoration: an eval number is
    meaningless without the configuration that produced it, and two runs
    are only comparable if you can prove what differed between them.
    """

    model_config = ConfigDict(extra="forbid")

    run_id: str = ""
    config_name: str = "current"
    mode: EvalMode = EvalMode.RETRIEVAL_ONLY
    n_questions: int = 0
    n_answerable: int = 0
    n_unanswerable: int = 0
    retrieval: RetrievalMetrics = Field(default_factory=RetrievalMetrics)
    answers: AnswerMetrics | None = None
    mean_latency_ms: float = 0.0
    p95_latency_ms: float = 0.0
    cost: CostReport = Field(default_factory=CostReport)
    config: dict[str, Any] = Field(default_factory=dict)
    config_fingerprint: str = ""
    corpus_chunks: int = 0
    golden_validation: GoldenValidationReport | None = None
    warnings: list[str] = Field(default_factory=list)
    duration_seconds: float = 0.0
    run_at: datetime = Field(default_factory=now)


class QuestionResult(BaseModel):
    """Per-question detail, so a bad aggregate can be traced to its cause.

    An aggregate metric tells you the system is weak; this tells you which
    five questions made it weak, which is the only actionable form.
    """

    model_config = ConfigDict(extra="forbid")

    qid: str
    question: str
    category: str = "general"
    is_answerable: bool = True
    retrieved_chunk_ids: list[str] = Field(default_factory=list)
    relevant_chunk_ids: list[str] = Field(default_factory=list)
    recall_at_5: float = 0.0
    reciprocal_rank: float = 0.0
    ndcg_at_5: float = 0.0
    first_relevant_rank: int | None = None
    answer_text: str = ""
    abstained: bool = False
    faithfulness: float | None = None
    coverage: float | None = None
    citation_accuracy: float | None = None
    cited_chunk_ids: list[str] = Field(default_factory=list)
    latency_ms: float = 0.0
    #: Plain-language diagnosis, e.g. "relevant chunk never retrieved".
    #: Computed once by the harness so the UI and the CLI agree on wording.
    diagnosis: str = ""


class AblationConfig(_Frozen):
    """One point in the design space being compared."""

    name: str
    use_hybrid: bool
    use_rerank: bool
    chunking_strategy: ChunkingStrategy
    use_mmr: bool = False
    sparse_retriever: str = "bm25"
    #: Candidate depth per retriever. ``None`` uses RETRIEVAL_TOP_K.
    #: Varied in the study because "how deep must we retrieve?" is a real
    #: design question with a cost: a deeper pool means more reranking work
    #: per query, and too shallow a pool caps recall no matter what the
    #: later stages do.
    retrieval_top_k: int | None = None
    #: Query-side rewriting: ``none``, ``expand`` or ``hyde``. Varied
    #: because "should we rewrite the question?" is a design question
    #: whose answer is not obvious on regulatory text — a fluent
    #: hypothetical can paraphrase away the circular number that
    #: discriminates, and that costs recall on exactly the questions the
    #: system exists to answer.
    query_rewrite: str = "none"
    #: Why this configuration is in the study at all. Printed in the
    #: results table so the comparison explains itself.
    rationale: str = ""


class SignificanceTest(BaseModel):
    """Paired permutation test against the baseline configuration.

    A difference in means is not a finding. This reports whether the
    difference survives shuffling the pairing between the two systems — a
    non-parametric test that makes no normality assumption, which matters
    on 40 questions where metric distributions are visibly not normal.

    ``p_value`` below alpha means the improvement is unlikely to be an
    artefact of which questions happen to be in the golden set.
    """

    model_config = ConfigDict(extra="forbid")

    metric: str
    baseline_mean: float
    variant_mean: float
    delta: float
    p_value: float
    is_significant: bool
    n_pairs: int
    permutations: int
    alpha: float = 0.05
    #: Standardised effect size, so "significant but tiny" is visible.
    effect_size: float = 0.0
    #: Smallest difference this sample size could reliably detect
    #: (α=0.05, power=0.80). A non-significant delta SMALLER than this
    #: means the experiment was underpowered, not that the effect is
    #: absent — two conclusions that call for opposite responses.
    minimum_detectable_effect: float = 0.0
    #: True when the baseline metric is already near its maximum, so no
    #: configuration has room to demonstrate an advantage.
    baseline_is_saturated: bool = False


class AblationEntry(BaseModel):
    """One configuration's results within an ablation study."""

    model_config = ConfigDict(extra="forbid")

    config: AblationConfig
    result: EvalResult
    is_baseline: bool = False
    #: Change vs the baseline, per metric.
    deltas: dict[str, float] = Field(default_factory=dict)
    significance: list[SignificanceTest] = Field(default_factory=list)
    chunks_indexed: int = 0
    index_build_seconds: float = 0.0
    #: True when chunk-level labels could not be used because this
    #: configuration re-chunks the corpus, so scoring fell back to
    #: document level. Coarser, comparable, and declared rather than hidden.
    document_level_scoring: bool = False


class AblationStudy(BaseModel):
    """The repository's most persuasive artefact: measured design choices."""

    model_config = ConfigDict(extra="forbid")

    study_id: str = ""
    entries: list[AblationEntry] = Field(default_factory=list)
    baseline_name: str = ""
    best_by_mrr: str = ""
    best_by_recall_at_5: str = ""
    n_questions: int = 0
    corpus_documents: int = 0
    total_duration_seconds: float = 0.0
    cost: CostReport = Field(default_factory=CostReport)
    #: Conclusions the numbers support — generated from the data, never
    #: hand-written, so the prose cannot drift from the table above it.
    findings: list[str] = Field(default_factory=list)
    run_at: datetime = Field(default_factory=now)


class GoldenQuestionRequest(_Request):
    question: str = Field(min_length=MIN_QUESTION_CHARS, max_length=MAX_QUESTION_CHARS)
    relevant_chunk_ids: list[str] = Field(default_factory=list)
    relevant_doc_ids: list[str] = Field(default_factory=list)
    expected_answer_points: list[str] = Field(default_factory=list)
    is_answerable: bool = True
    category: str = "general"
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    notes: str = ""

    @field_validator("relevant_chunk_ids")
    @classmethod
    def _answerable_needs_labels(cls, v: list[str]) -> list[str]:
        return list(dict.fromkeys(v))


class GoldenQuestionResponse(_Response):
    question: GoldenQuestion
    #: True when every referenced chunk id exists in the live index.
    resolves_against_index: bool = True


class PagedGoldenQuestions(_Response):
    items: list[GoldenQuestion]
    meta: PageMeta
    validation: GoldenValidationReport | None = None


class EvaluateRequest(_Request):
    #: ``retrieval_only`` costs nothing and is the one to run constantly
    #: while tuning; retrieval quality is the ceiling on answer quality,
    #: so measuring it first is both cheaper and more informative.
    mode: EvalMode = EvalMode.RETRIEVAL_ONLY
    config_name: str = Field(default="current", max_length=80)
    #: Restrict to one category, to isolate where the system is weak.
    category: str | None = None
    limit: int | None = Field(default=None, ge=1, le=500)
    persist: bool = True


class EvaluateResponse(_Response):
    result: EvalResult
    per_question: list[QuestionResult] = Field(default_factory=list)


class EvalRunSummary(_Response):
    """Row in the run history, so a regression is visible over time."""

    run_id: str
    config_name: str
    mode: EvalMode
    n_questions: int
    recall_at_5: float
    mrr: float
    ndcg_at_5: float
    faithfulness: float | None = None
    citation_accuracy: float | None = None
    mean_latency_ms: float
    estimated_usd: float
    config_fingerprint: str
    run_at: datetime


class PagedEvalRuns(_Response):
    items: list[EvalRunSummary]
    meta: PageMeta


class AblationRequest(_Request):
    #: Blank means the built-in six-configuration study from the guide.
    config_names: list[str] = Field(default_factory=list)
    #: In-memory store by default: an ablation builds one index per
    #: configuration, and doing that in Postgres would be dominated by I/O
    #: for no gain in the comparison's validity.
    store: Literal["memory", "pgvector"] = "memory"
    mode: EvalMode = EvalMode.RETRIEVAL_ONLY
    persist: bool = True


class AblationResponse(_Response):
    study: AblationStudy


# ── Answer feedback ──────────────────────────────────────────────────


class FeedbackRequest(_Request):
    """A reader's verdict on one answer.

    The passages are supplied by the client because they are what that
    reader actually saw. Re-retrieving them server-side would record what
    retrieval returns *now*, under whatever configuration is in force
    now — which is a different fact from the one being complained about.

    passage-গুলো client পাঠায়, কারণ পাঠক সেগুলোই দেখেছিলেন। সার্ভারে নতুন
    করে retrieve করলে সেটা এখনকার ফল হতো, অভিযোগের বিষয় নয়।
    """

    question: str = Field(min_length=3, max_length=1000)
    verdict: Literal["helpful", "wrong", "incomplete"]
    answer_text: str = Field(default="", max_length=20_000)
    comment: str = Field(default="", max_length=2000)
    retrieved_chunk_ids: list[str] = Field(default_factory=list, max_length=50)
    cited_chunk_ids: list[str] = Field(default_factory=list, max_length=50)
    abstained: bool = False
    config_fingerprint: str = Field(default="", max_length=64)


class FeedbackItem(_Response):
    """One row of the review queue."""

    id: int
    question: str
    answer_text: str
    verdict: str
    comment: str
    retrieved_chunk_ids: list[str]
    cited_chunk_ids: list[str]
    abstained: bool
    config_fingerprint: str
    submitted_by: str | None = None
    status: str
    reviewed_by: str | None = None
    promoted_qid: str | None = None
    created_at: datetime
    #: False when the fingerprint differs from the configuration now in
    #: force. Feedback about an answer nobody can reproduce is not
    #: actionable, and hiding that would waste a reviewer's time.
    matches_current_config: bool = True


class PagedFeedback(_Response):
    items: list[FeedbackItem] = Field(default_factory=list)
    meta: PageMeta


class PromoteFeedbackRequest(_Request):
    """Turn one complaint into a golden question.

    Every label field is explicit rather than inferred. The retrieved
    chunk ids are only CANDIDATES — retrieval returning a passage is not
    evidence that the passage answers the question, and a label built
    from what retrieval returned would score the system against its own
    output.

    retrieval যা ফিরিয়েছে সেগুলো শুধু প্রার্থী — সেগুলোকেই label ধরে নিলে
    সিস্টেমকে তার নিজের ফলের বিপরীতেই মাপা হতো।
    """

    relevant_chunk_ids: list[str] = Field(default_factory=list, max_length=50)
    relevant_doc_ids: list[str] = Field(default_factory=list, max_length=50)
    expected_answer_points: list[str] = Field(default_factory=list, max_length=20)
    is_answerable: bool = True
    category: str = "general"
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    notes: str = ""
