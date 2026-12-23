"""Answer-quality metrics: faithfulness, coverage, citation accuracy.

Two of these are exact and two are estimates. The distinction is stated
everywhere the numbers appear, because blurring it is how an evaluation
harness becomes theatre.

**Exact — trust these.**
``citation_accuracy``  Are the cited chunks in the golden relevant set?
                       Set membership. No model involved. Arithmetic.
``citation_presence``  Did the answer cite anything at all? A count.

**Estimated — useful, but qualified.**
``faithfulness``       LLM-as-judge. The judge shares blind spots with the
                       generator and prefers familiar phrasing, which
                       inflates the score. Mitigated here by configuring a
                       *different model family* as judge, and by asking
                       for a claim-by-claim verdict rather than a holistic
                       rating. It remains a RELATIVE signal between
                       configurations, not an absolute truth, and the
                       README says so.
``answer_coverage``    Deterministic substring matching against expected
                       key points. Free and perfectly reproducible, but
                       paraphrase-blind. Mitigated by writing golden
                       points as the exact figures and defined terms a
                       correct answer must contain.

দুটো মাপ নিখুঁত (citation), দুটো অনুমান (faithfulness, coverage)। এই
পার্থক্য প্রতিটা জায়গায় স্পষ্ট করে লেখা — না লিখলে eval harness-টা
লোকদেখানো হয়ে যায়।

NaN is used for "not applicable", never 0.0. A question with no expected
points has undefined coverage; scoring it zero would be a measurement of
nothing that still drags the mean down.
"""

from __future__ import annotations

import math
import statistics

from src.common.logging import get_logger
from src.config import Settings, get_settings
from src.exceptions import LLMError
from src.harness.schemas import AnswerMetrics, ConfidenceInterval, GoldenQuestion
from src.llm import prompts
from src.llm.client import LLMClient
from src.rag.generation.schemas import Answer

log = get_logger(__name__)

NOT_APPLICABLE = float("nan")


def is_applicable(value: float) -> bool:
    """NaN marks not-applicable. ``NaN != NaN``, which is the whole trick."""
    return value == value


def mean_applicable(values: list[float]) -> float:
    """Mean over applicable values only, 0.0 when none apply."""
    usable = [v for v in values if is_applicable(v)]
    return round(sum(usable) / len(usable), 4) if usable else 0.0


class FaithfulnessJudge:
    """Grades whether an answer is supported by the context it was given."""

    def __init__(self, client: LLMClient, settings: Settings | None = None) -> None:
        self.client = client
        self.settings = settings or get_settings()

    @property
    def label(self) -> str:
        return self.client.label

    # ── Faithfulness (LLM-as-judge) ──────────────────────────────────

    def score_faithfulness(self, answer: Answer) -> float:
        """Share of the answer's claims that the context supports.

        A correct abstention scores **1.0**: declining to answer when the
        context is thin is perfectly faithful behaviour. Scoring it zero
        would punish exactly the conduct this system is built to encourage,
        and would make a cautious configuration look worse than a
        hallucinating one.

        A provider failure returns NaN, not 0.0. An unreachable judge is
        missing data, not evidence of an unfaithful answer.

        সঠিক abstention-এর স্কোর ১.০ — তথ্য না থাকলে উত্তর না দেওয়াই
        সবচেয়ে সৎ আচরণ। এটাকে শূন্য দিলে সিস্টেমের মূল গুণটাই শাস্তি পায়।
        """
        if answer.abstained:
            return 1.0
        if not answer.retrieved:
            return 0.0

        context_block = "\n\n---\n\n".join(
            f"[C{position}] {item.chunk.text}"
            for position, item in enumerate(answer.retrieved, start=1)
        )
        user_prompt = prompts.judge_user_prompt(context_block=context_block, answer=answer.answer)
        system_prompt = prompts.judge_system_prompt()

        # Several independent samples, median taken. A judge at
        # temperature 0 is still not deterministic across providers, and
        # the median is robust to a single outlier verdict in a way the
        # mean is not. JUDGE_SAMPLES=1 while developing, 3 for a number
        # that gets published.
        scores: list[float] = []
        for attempt in range(self.settings.judge_samples):
            try:
                data = self.client.complete_json(
                    user_prompt,
                    system=system_prompt,
                    temperature=self.settings.judge_temperature,
                )
            except (LLMError, ValueError, TypeError) as exc:
                log.warning("Judge sample %d failed: %s", attempt + 1, exc)
                continue

            total = int(data.get("total_count", 0) or 0)
            supported = int(data.get("supported_count", 0) or 0)

            if total <= 0:
                # The judge found no claims. For a non-empty answer that is
                # a judge failure, not a faithfulness verdict of zero.
                claims = data.get("claims") or []
                if not claims:
                    log.debug("Judge identified no claims — recording as not applicable")
                    continue
                total = len(claims)
                supported = sum(1 for c in claims if c.get("supported") is True)

            scores.append(min(max(supported / total, 0.0), 1.0))

        if not scores:
            return NOT_APPLICABLE
        return round(statistics.median(scores), 4)

    # ── Coverage (exact substring) ────────────────────────────────────

    @staticmethod
    def score_coverage(answer: Answer, golden: GoldenQuestion) -> float:
        """Share of expected key points present in the answer.

        A case-insensitive substring check, chosen over an LLM call
        deliberately: it is deterministic, free, and reproducible by
        anyone, which matters more here than tolerance of paraphrase. Its
        blindness to rewording is the stated reason golden points must be
        written as the exact figures and terms a correct answer contains.

        Digits are compared with separators removed, so "10,00,000" in the
        label matches "1000000" in the answer. A formatting difference is
        not a wrong answer.
        """
        if not golden.expected_answer_points:
            return NOT_APPLICABLE
        if golden.is_answerable is False:
            return NOT_APPLICABLE

        haystack = answer.answer.lower()
        # Separator-stripped variant, for numeric comparison only.
        haystack_digits = haystack.replace(",", "").replace(" ", "")

        hits = 0
        for point in golden.expected_answer_points:
            needle = point.lower().strip()
            if not needle:
                continue
            if needle in haystack or needle.replace(",", "").replace(" ", "") in haystack_digits:
                hits += 1

        return round(hits / len(golden.expected_answer_points), 4)

    # ── Citation accuracy (exact set membership) ──────────────────────

    @staticmethod
    def score_citation_accuracy(answer: Answer, golden: GoldenQuestion) -> float:
        """Share of cited chunks that are genuinely relevant. Exact.

        The most trustworthy number in this harness: no model is involved,
        only set membership against the hand-written labels.

        Falls back to **document-level** matching when chunk-level labels
        are unavailable — which happens in the ablation, where a different
        chunking strategy invalidates every chunk id. Coarser, and the
        caller is told via the ablation entry's ``document_level_scoring``
        flag rather than silently handed a different kind of number.
        """
        if not answer.citations:
            return NOT_APPLICABLE
        if not golden.relevant_chunk_ids and not golden.relevant_doc_ids:
            return NOT_APPLICABLE

        cited_chunks = [c.chunk_id for c in answer.citations]

        if golden.relevant_chunk_ids:
            relevant = set(golden.relevant_chunk_ids)
            correct = sum(1 for chunk_id in cited_chunks if chunk_id in relevant)
            return round(correct / len(cited_chunks), 4)

        relevant_docs = set(golden.relevant_doc_ids)
        correct = sum(1 for c in answer.citations if c.doc_id in relevant_docs)
        return round(correct / len(answer.citations), 4)


def aggregate_answers(
    rows: list[tuple[Answer, GoldenQuestion, float]],
    *,
    judge_label: str = "",
    judge_is_independent: bool = False,
    intervals: dict[str, ConfidenceInterval] | None = None,
) -> AnswerMetrics:
    """Aggregate answer metrics over a run.

    ``rows`` is ``(answer, golden_question, faithfulness_score)``; the
    faithfulness score is passed in because computing it costs an LLM call
    that the caller already paid for and may want to batch or skip.

    Two abstention rates are reported, not one:

    ``correct_abstention_rate``  of the unanswerable questions, how many
                                 were correctly declined? The benefit.
    ``over_abstention_rate``     of the answerable questions, how many
                                 were wrongly declined? The cost.

    Reporting only the first would let a system that abstains on
    everything score 1.00 and look excellent. Both together make the
    trade-off visible, which is the honest presentation.

    দুই রকম abstention rate দেখানো হয় — শুধু প্রথমটা দেখালে সব প্রশ্নে
    abstain করা সিস্টেমও নিখুঁত দেখাবে। দুটো একসাথে দিলেই সত্যিটা বোঝা যায়।
    """
    coverage_scores = [
        FaithfulnessJudge.score_coverage(answer, golden) for answer, golden, _ in rows
    ]
    citation_scores = [
        FaithfulnessJudge.score_citation_accuracy(answer, golden) for answer, golden, _ in rows
    ]
    faithfulness_scores = [score for _, _, score in rows]

    answerable = [(a, g) for a, g, _ in rows if g.is_answerable]
    unanswerable = [(a, g) for a, g, _ in rows if not g.is_answerable]

    citation_presence = (
        round(sum(1 for a, _ in answerable if a.citations) / len(answerable), 4)
        if answerable
        else 0.0
    )
    correct_abstention = (
        round(sum(1 for a, _ in unanswerable if a.abstained) / len(unanswerable), 4)
        if unanswerable
        else NOT_APPLICABLE
    )
    over_abstention = (
        round(sum(1 for a, _ in answerable if a.abstained) / len(answerable), 4)
        if answerable
        else 0.0
    )
    unsupported_amounts = (
        round(sum(1 for a, _, _ in rows if a.unsupported_amounts) / len(rows), 4) if rows else 0.0
    )

    return AnswerMetrics(
        faithfulness=mean_applicable(faithfulness_scores),
        answer_coverage=mean_applicable(coverage_scores),
        citation_accuracy=mean_applicable(citation_scores),
        citation_presence=citation_presence,
        correct_abstention_rate=0.0 if math.isnan(correct_abstention) else correct_abstention,
        over_abstention_rate=over_abstention,
        unsupported_amount_rate=unsupported_amounts,
        judge=judge_label,
        judge_is_independent=judge_is_independent,
        intervals=intervals or {},
    )


def answer_metric_scores(
    rows: list[tuple[Answer, GoldenQuestion, float]],
) -> dict[str, list[float]]:
    """Per-question answer scores, for bootstrapping.

    NaN entries are stripped per metric, so an interval is computed over
    the questions where that metric actually applies — not over a mixture
    of real scores and not-applicable placeholders.
    """
    raw = {
        "faithfulness": [score for _, _, score in rows],
        "answer_coverage": [FaithfulnessJudge.score_coverage(a, g) for a, g, _ in rows],
        "citation_accuracy": [FaithfulnessJudge.score_citation_accuracy(a, g) for a, g, _ in rows],
    }
    return {name: [v for v in values if is_applicable(v)] for name, values in raw.items()}
