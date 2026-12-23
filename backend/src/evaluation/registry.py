"""The metric registry: one key per metric, with everything needed to run it.

A registry rather than a scatter of imports, for one reason that matters
in a financial project: **a published number has to name its own
definition.** "Recall@5 = 0.988" means nothing unless the reader can see
which implementation produced it, what it required as input, and whether a
model was involved in the verdict. Each row below answers all three.

প্রকাশিত প্রতিটা সংখ্যা যেন নিজের সংজ্ঞা নিজেই বলতে পারে — কোন
implementation, কী input লাগে, আর কোনো মডেল রায় দিয়েছে কি না।

``required_fields`` is the load-bearing column. A judged metric needs an
answer; a retrieval metric needs labelled chunk ids. Asking for a metric
the sample cannot support should fail with "this sample has no answer to
grade", not with a zero that looks like a bad score.

শূন্য আর "মাপা যায়নি" এক জিনিস নয় — এই কলামটাই দুটোকে আলাদা রাখে।
"""

from __future__ import annotations

from dataclasses import dataclass, field

from src.evaluation.schemas import ResultKind


@dataclass(frozen=True, slots=True)
class MetricSpec:
    """One metric: what it is called, what computes it, what it needs."""

    key: str
    kind: ResultKind
    summary: str

    #: Dotted path to the implementation. A string rather than the callable
    #: itself so that importing the registry never imports a framework or
    #: a model — the adapters resolve it when a suite actually runs.
    implementation: str

    #: Fields of ``EvaluationSample`` that must be populated. Checked
    #: before the metric runs, so an unmeasurable sample is reported as
    #: unmeasurable instead of scored zero.
    required_fields: tuple[str, ...]

    #: Cut-off below which the metric is treated as failing. ``None``
    #: means the metric is reported but not gated — which is honest for a
    #: measure nobody has agreed a threshold for yet.
    threshold: float | None = None

    #: Framework that owns the metric, when one does. In-house
    #: deterministic metrics say "builtin".
    framework: str = "builtin"

    #: Bumped whenever the definition changes, so an old report cannot be
    #: silently compared against a new definition.
    version: str = "1.0.0"

    tags: tuple[str, ...] = field(default_factory=tuple)


#: Retrieval metrics are computed from labelled chunk ids alone — no model,
#: no cost, fully reproducible. These are the numbers a reviewer can
#: regenerate on a laptop in seconds, which is why they are the ones the
#: README leads with.
_RETRIEVAL: tuple[MetricSpec, ...] = (
    MetricSpec(
        key="recall_at_k",
        kind="deterministic",
        summary=(
            "Share of labelled chunks found within the top k. The ceiling on answer quality: "
            "nothing retrieved cannot be cited."
        ),
        implementation="src.harness.metrics:recall_at_k",
        required_fields=("expected_chunk_ids", "retrieved"),
        threshold=0.90,
        tags=("retrieval", "free"),
    ),
    MetricSpec(
        key="precision_at_k",
        kind="deterministic",
        summary=(
            "Share of returned passages that are labelled relevant. Denominator is results "
            "returned, not k."
        ),
        implementation="src.harness.metrics:precision_at_k",
        required_fields=("expected_chunk_ids", "retrieved"),
        tags=("retrieval", "free"),
    ),
    MetricSpec(
        key="mrr",
        kind="deterministic",
        summary=(
            "Reciprocal of the first relevant rank. Rewards putting the right passage first, "
            "not merely somewhere."
        ),
        implementation="src.harness.metrics:reciprocal_rank",
        required_fields=("expected_chunk_ids", "retrieved"),
        threshold=0.80,
        tags=("retrieval", "free"),
    ),
    MetricSpec(
        key="ndcg_at_k",
        kind="deterministic",
        summary=("Rank-discounted gain. The position-sensitive view the other three lack."),
        implementation="src.harness.metrics:ndcg_at_k",
        required_fields=("expected_chunk_ids", "retrieved"),
        tags=("retrieval", "free"),
    ),
    MetricSpec(
        key="hit_rate",
        kind="deterministic",
        summary=(
            "Whether anything relevant was found at all. Blunt, and the first thing to check "
            "when a number collapses."
        ),
        implementation="src.harness.metrics:hit",
        required_fields=("expected_chunk_ids", "retrieved"),
        tags=("retrieval", "free"),
    ),
)

#: Answer metrics that need no model either. Citation accuracy is an exact
#: set comparison, and the monetary guardrail compares Decimal values — so
#: both are as reproducible as the retrieval metrics above.
_ANSWER_DETERMINISTIC: tuple[MetricSpec, ...] = (
    MetricSpec(
        key="citation_accuracy",
        kind="deterministic",
        summary=(
            "Exact set membership: every cited chunk was actually retrieved. A fabricated "
            "citation scores zero, never partial credit."
        ),
        implementation="src.harness.judge:score_citation_accuracy",
        required_fields=("answer", "citations", "retrieved"),
        threshold=0.85,
        tags=("answer", "free", "citations"),
    ),
    MetricSpec(
        key="unsupported_amount_rate",
        kind="deterministic",
        summary=(
            "Monetary figures in the answer that appear in no retrieved passage. The single "
            "most damaging error in a compliance answer; target is 0.000."
        ),
        implementation="src.guardrails.validators.monetary_figures:unsupported_amounts",
        required_fields=("answer", "retrieved"),
        threshold=0.0,
        tags=("answer", "free", "guardrail"),
    ),
    MetricSpec(
        key="correct_abstention_rate",
        kind="deterministic",
        summary=(
            "Share of unanswerable questions the system declined. Abstaining correctly is a "
            "result, not a failure."
        ),
        implementation="src.harness.judge:aggregate_answers",
        required_fields=("abstained",),
        threshold=0.90,
        tags=("answer", "free", "abstention"),
    ),
    MetricSpec(
        key="over_abstention_rate",
        kind="deterministic",
        summary=(
            "Share of ANSWERABLE questions wrongly declined. Reported beside correct "
            "abstention, because a system that abstains always scores perfectly on the other "
            "one."
        ),
        implementation="src.harness.judge:aggregate_answers",
        required_fields=("abstained",),
        threshold=0.10,
        tags=("answer", "free", "abstention"),
    ),
)

#: Judged metrics cost inference and introduce a second model's opinion.
#: The judge must differ from the generator — a model grading its own
#: output agrees with itself and measures nothing — so every judged result
#: carries ``judge_is_independent``.
_JUDGED: tuple[MetricSpec, ...] = (
    MetricSpec(
        key="faithfulness",
        kind="judged",
        summary=(
            "Whether each claim is supported by the cited passages. Judged by an independent "
            "model; the median of N samples."
        ),
        implementation="src.harness.judge:score_faithfulness",
        required_fields=("answer", "retrieved"),
        threshold=0.90,
        framework="builtin-judge",
        tags=("answer", "judged", "paid"),
    ),
    MetricSpec(
        key="coverage",
        kind="judged",
        summary=(
            "Whether the answer addresses what was asked. Substring-based with digits compared "
            "separator-stripped, so formatting cannot fake a match."
        ),
        implementation="src.harness.judge:score_coverage",
        required_fields=("answer", "expected_answer"),
        threshold=0.80,
        framework="builtin-judge",
        tags=("answer", "judged"),
    ),
)

REGISTRY: dict[str, MetricSpec] = {
    spec.key: spec for spec in (*_RETRIEVAL, *_ANSWER_DETERMINISTIC, *_JUDGED)
}


def get(key: str) -> MetricSpec:
    """Look up a metric, failing with the list of valid keys.

    An unknown metric key is a typo in a configuration file, and the only
    useful error message is the one that shows what was available.
    """
    try:
        return REGISTRY[key]
    except KeyError:
        raise KeyError(
            f"Unknown metric {key!r}. Registered: {', '.join(sorted(REGISTRY))}"
        ) from None


def free_metrics() -> tuple[str, ...]:
    """Metrics that cost nothing to run — the reproducible subset.

    This is the set behind ``make eval``: every number a reviewer can
    regenerate without an API key, a GPU or a paid provider.
    """
    return tuple(sorted(k for k, s in REGISTRY.items() if "free" in s.tags))


def judged_metrics() -> tuple[str, ...]:
    """Metrics that require a model, and therefore a cost guard."""
    return tuple(sorted(k for k, s in REGISTRY.items() if s.kind == "judged"))


def unmeasurable_fields(spec: MetricSpec, sample: object) -> tuple[str, ...]:
    """Required fields this sample cannot supply.

    Returns the empty tuple when the metric can run. A non-empty result is
    the reason to report "not measured" rather than to score zero.
    """
    missing: list[str] = []
    for name in spec.required_fields:
        value = getattr(sample, name, None)
        # `abstained=False` is a real value, not an absence — hence the
        # explicit bool check before treating a falsy value as missing.
        empty = value is None or (isinstance(value, (str, tuple, list, set)) and not value)
        if empty and not isinstance(value, bool):
            missing.append(name)
    return tuple(missing)
