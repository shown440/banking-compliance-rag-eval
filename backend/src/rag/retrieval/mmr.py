"""Maximal Marginal Relevance — trading a little relevance for coverage.

::

    score(d) = λ · relevance(d) − (1 − λ) · max similarity(d, selected)

The problem it solves is concrete: overlapping chunks mean the same
provision can occupy three of five context slots, so the model sees one
rule three times and the other two rules not at all.

একই বিধান তিনটা slot দখল করলে মডেল বাকি দুটো নিয়ম দেখেই না — MMR সেটা ঠেকায়।

**Off by default, on evidence.** On a corpus chunked by section there is
little duplication to remove, and the ablation shows MMR costs more than
it returns there. That is a result worth having rather than a feature
worth enabling unconditionally.

A pure function, not a method: it takes the embedder it needs, so the
calculation can be tested against hand-built vectors without standing up a
retriever or a store.
"""

from __future__ import annotations

from src.llm.embeddings import Embedder
from src.rag.schemas import Retrieved


def maximal_marginal_relevance(
    embedder: Embedder,
    query: str,
    candidates: list[Retrieved],
    k: int,
    lam: float,
) -> list[Retrieved]:
    """Maximal Marginal Relevance — reduce near-duplicate passages.

        score(d) = λ · relevance(d) − (1 − λ) · max similarity(d, selected)

    The problem it solves is concrete: overlapping chunks mean the same
    provision can occupy three of five context slots, so the model sees
    one rule three times and the other two rules not at all. MMR trades
    a little relevance for coverage.

    Off by default. On a corpus chunked by section there is little
    duplication to remove, and the ablation shows MMR costs more than
    it returns there — which is a result worth having rather than a
    feature worth enabling unconditionally.
    """
    if len(candidates) <= k:
        return candidates

    query_vector = embedder.encode_one(query)
    matrix = embedder.encode([c.chunk.text for c in candidates])
    relevance = matrix @ query_vector

    selected: list[int] = []
    remaining = set(range(len(candidates)))

    while len(selected) < k and remaining:
        best_index, best_score = -1, -float("inf")
        for index in remaining:
            redundancy = max(
                (float(matrix[index] @ matrix[chosen]) for chosen in selected),
                default=0.0,
            )
            score = lam * float(relevance[index]) - (1.0 - lam) * redundancy
            if score > best_score:
                best_index, best_score = index, score
        selected.append(best_index)
        remaining.discard(best_index)

    return [candidates[i] for i in selected]
