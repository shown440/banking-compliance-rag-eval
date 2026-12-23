"""Retrieval metrics, implemented from first principles.

Each function answers a different question about the same ranked list, and
all of them are reported because any one alone is misleading:

``recall@k``      Did we find the material at all?
                  This is the **ceiling** on answer quality. A passage
                  never retrieved cannot be cited, however good the model.
``precision@k``   How much of the context window is wasted?
``reciprocal_rank`` How far down the list is the first good passage?
``ndcg@k``        How close is our ordering to the ideal ordering?
                  Recall is blind to position; nDCG is not. That matters
                  because models weight earlier context more heavily, so
                  the same five passages in a different order produce
                  different answers.

Every function is total: an empty relevant set, a short result list, or
``k`` larger than the list returns a defined value rather than raising.
Evaluation code that throws on an edge case gets wrapped in a try/except
and the exception becomes a silent zero, which is strictly worse.

প্রতিটা metric আলাদা প্রশ্নের উত্তর দেয়, তাই সবগুলোই দেখানো হয় — একটা
সংখ্যা একা বিভ্রান্তিকর।
"""

from __future__ import annotations

import math

from src.harness.schemas import ConfidenceInterval, RetrievalMetrics
from src.rag.schemas import Retrieved


def recall_at_k(retrieved_ids: list[str], relevant_ids: set[str], k: int) -> float:
    """Share of the relevant passages that appear in the top ``k``.

    Worked example — relevant = {a, b}, retrieved = [a, x, y]:
        top 3 ∩ relevant = {a} → 1/2 = 0.5

    Returns 0.0 for an empty relevant set. That case is excluded from
    aggregation rather than counted, because a question with no labels
    cannot measure retrieval — including it as a zero would drag the mean
    down and look like a retrieval failure.
    """
    if not relevant_ids or k <= 0:
        return 0.0
    top = set(retrieved_ids[:k])
    return len(top & relevant_ids) / len(relevant_ids)


def precision_at_k(retrieved_ids: list[str], relevant_ids: set[str], k: int) -> float:
    """Share of the top ``k`` that is relevant.

    The denominator is the number of results ACTUALLY returned, not ``k``.
    If only two passages were retrieved and ``k`` is 5, dividing by 5
    would penalise the retriever for results it never claimed to have.
    """
    if k <= 0:
        return 0.0
    top = retrieved_ids[:k]
    if not top:
        return 0.0
    return sum(1 for chunk_id in top if chunk_id in relevant_ids) / len(top)


def reciprocal_rank(retrieved_ids: list[str], relevant_ids: set[str]) -> float:
    """``1 / rank`` of the first relevant result; 0 if there is none.

    Rank 1 → 1.0, rank 2 → 0.5, rank 5 → 0.2. Averaged over questions this
    is MRR. It is sensitive to the top of the list in a way recall is not:
    moving the right passage from rank 5 to rank 1 does not change
    recall@5 at all, but it changes MRR from 0.2 to 1.0 — and it changes
    the answer the model produces, which is what we actually care about.
    """
    for position, chunk_id in enumerate(retrieved_ids, start=1):
        if chunk_id in relevant_ids:
            return 1.0 / position
    return 0.0


def first_relevant_rank(retrieved_ids: list[str], relevant_ids: set[str]) -> int | None:
    """Rank of the first relevant result, or ``None``.

    Reported per question because it is the most diagnostic single number:
    ``None`` means retrieval failed outright, 7 means retrieval worked and
    ranking failed. Different problems, different fixes.
    """
    for position, chunk_id in enumerate(retrieved_ids, start=1):
        if chunk_id in relevant_ids:
            return position
    return None


def dcg_at_k(gains: list[float], k: int) -> float:
    """Discounted Cumulative Gain with the standard ``log2(i+1)`` discount.

    Position ``i`` (1-based) contributes ``gain / log2(i + 1)``, so rank 1
    is undiscounted, rank 2 is divided by log2(3) ≈ 1.585, and so on. The
    discount is what encodes "earlier is better".
    """
    return sum(gain / math.log2(position + 1) for position, gain in enumerate(gains[:k], start=1))


def ndcg_at_k(retrieved_ids: list[str], relevant_ids: set[str], k: int) -> float:
    """Normalised DCG — achieved DCG divided by the best achievable DCG.

    Binary relevance: a passage is relevant or it is not. Graded relevance
    would need graded labels, and asking a human to rate passages on a
    four-point scale produces labels that do not replicate. A binary
    judgement does replicate, so the metric rests on something solid.

    Worked example — one relevant passage at rank 2, k = 2:
        DCG  = 1 / log2(3) ≈ 0.6309
        IDCG = 1 / log2(2) = 1.0
        nDCG ≈ 0.6309
    The test suite asserts exactly this value.
    """
    if not relevant_ids or k <= 0:
        return 0.0
    gains = [1.0 if chunk_id in relevant_ids else 0.0 for chunk_id in retrieved_ids]
    # Ideal ranking: every relevant passage first, capped at k — you cannot
    # place more relevant results than exist, nor more than k.
    ideal = [1.0] * min(len(relevant_ids), k)
    best = dcg_at_k(ideal, k)
    return dcg_at_k(gains, k) / best if best > 0 else 0.0


def hit(retrieved_ids: list[str], relevant_ids: set[str]) -> float:
    """1.0 if at least one relevant passage was retrieved, else 0.0."""
    return 1.0 if set(retrieved_ids) & relevant_ids else 0.0


def ids_of(retrieved: list[Retrieved]) -> list[str]:
    """Chunk ids in rank order."""
    return [item.chunk.chunk_id for item in retrieved]


# ── Aggregation ───────────────────────────────────────────────────────

#: ``(metric name, function over (retrieved_ids, relevant_ids))``.
#: Declared as data so aggregation, bootstrapping and the significance
#: test all iterate the same definitions — no metric can be computed one
#: way for the mean and another way for its confidence interval.
METRIC_FUNCTIONS: dict[str, object] = {
    "recall_at_1": lambda r, g: recall_at_k(r, g, 1),
    "recall_at_3": lambda r, g: recall_at_k(r, g, 3),
    "recall_at_5": lambda r, g: recall_at_k(r, g, 5),
    "recall_at_10": lambda r, g: recall_at_k(r, g, 10),
    "precision_at_5": lambda r, g: precision_at_k(r, g, 5),
    "mrr": reciprocal_rank,
    "ndcg_at_5": lambda r, g: ndcg_at_k(r, g, 5),
    "ndcg_at_10": lambda r, g: ndcg_at_k(r, g, 10),
    "hit_rate": hit,
}

#: Pairs of (retrieved ids in rank order, relevant id set) — one per question.
QuestionPairs = list[tuple[list[str], set[str]]]


def per_question_scores(pairs: QuestionPairs) -> dict[str, list[float]]:
    """Every metric, for every question, unaggregated.

    The unaggregated scores are what the bootstrap and the permutation
    test resample. Computing them once and sharing them means the mean and
    its interval are guaranteed to describe the same numbers.
    """
    scorable = [(r, g) for r, g in pairs if g]
    return {
        name: [float(function(r, g)) for r, g in scorable]  # type: ignore[operator]
        for name, function in METRIC_FUNCTIONS.items()
    }


def aggregate_retrieval(
    pairs: QuestionPairs,
    intervals: dict[str, ConfidenceInterval] | None = None,
) -> RetrievalMetrics:
    """Mean each metric over the questions that have labels.

    Questions with an empty relevant set are **excluded**, not scored as
    zero. Those are the deliberately unanswerable abstention tests: they
    have no retrieval ground truth by design, and counting them as
    retrieval failures would make a correctly-abstaining system look like
    a broken retriever.

    label নেই এমন প্রশ্ন বাদ দেওয়া হয়, শূন্য ধরা হয় না — ওগুলো abstention
    পরীক্ষা, retrieval-এর ব্যর্থতা নয়।
    """
    scores = per_question_scores(pairs)
    count = len(next(iter(scores.values()), []))
    if count == 0:
        return RetrievalMetrics(intervals=intervals or {})

    def mean(name: str) -> float:
        return round(sum(scores[name]) / count, 4)

    return RetrievalMetrics(
        recall_at_1=mean("recall_at_1"),
        recall_at_3=mean("recall_at_3"),
        recall_at_5=mean("recall_at_5"),
        recall_at_10=mean("recall_at_10"),
        precision_at_5=mean("precision_at_5"),
        mrr=mean("mrr"),
        ndcg_at_5=mean("ndcg_at_5"),
        ndcg_at_10=mean("ndcg_at_10"),
        hit_rate=mean("hit_rate"),
        intervals=intervals or {},
    )


def diagnose(
    retrieved_ids: list[str],
    relevant_ids: set[str],
    *,
    final_top_k: int,
    abstained: bool = False,
    is_answerable: bool = True,
) -> str:
    """One-line plain-language diagnosis for a single question.

    Written once here so the CLI, the API and the UI never disagree about
    what a result means — and so a weak aggregate can be traced to named
    causes rather than inspected by hand. Each phrase maps to a different
    fix, which is the whole value:

        never retrieved          → corpus, chunking, or wrong labels
        retrieved below cut-off  → raise FINAL_TOP_K, or fix the reranker
        retrieved, ranked low    → reranking or fusion
        retrieved first, ignored → the prompt or the model
    """
    if not is_answerable:
        return (
            "correct abstention (unanswerable by design)"
            if abstained
            else "FAILED to abstain on an unanswerable question"
        )

    if not relevant_ids:
        return "no golden labels — cannot score retrieval"

    rank = first_relevant_rank(retrieved_ids, relevant_ids)
    if rank is None:
        return "relevant passage never retrieved — fix recall before anything else"
    if rank > final_top_k:
        return (
            f"relevant passage at rank {rank}, outside the top {final_top_k} "
            "sent to the model — reranking or FINAL_TOP_K"
        )
    if rank > 1:
        return f"relevant passage retrieved at rank {rank} — ordering could improve"
    if abstained:
        return "abstained despite having the right passage at rank 1 — relevance floor too high"
    return "relevant passage at rank 1"
