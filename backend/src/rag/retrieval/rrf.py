"""Reciprocal Rank Fusion — combining two rankings without tuning a weight.

Why RRF rather than weighted score averaging
────────────────────────────────────────────
BM25 scores are unbounded and corpus-dependent; cosine similarities live
in [-1, 1]. A weighted sum of the two needs a normalisation that must be
re-tuned whenever the corpus changes — and that tuning then becomes a
hyperparameter you have to defend. RRF uses only the RANKS, which are
scale-free::

    RRF(d) = Σ_i  1 / (k + rank_i(d))

A document found by both retrievers accumulates two terms and outranks one
found by a single retriever at a similar position. Agreement between
independent methods is treated as evidence — which is the whole idea.

RRF কেন: BM25 score আর cosine similarity-র scale সম্পূর্ণ আলাদা, তাই যোগ
করা যায় না। RRF শুধু rank ব্যবহার করে, আর rank-এর কোনো scale নেই।

``k`` is left at its published default of 60 and is **not** tuned here.
Tuning it on 155 questions would fit the noise, and the harness says so.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.providers.vector_store.base import Chunk, ScoredChunk
from src.rag.constants import RetrievalMethod
from src.rag.schemas import Retrieved


@dataclass
class _Accumulator:
    """One document's running fusion state.

    A dataclass rather than a dict because the fields are a fixed,
    known set and three of them feed a float arithmetic expression. A
    ``dict[str, object]`` types every read as ``object``, which forces a
    cast at each use and means a typo in a key is a runtime KeyError
    instead of a type error.

    dict-এর বদলে dataclass: field-গুলো নির্দিষ্ট, আর key-র বানান ভুল করলে
    runtime-এর আগেই ধরা পড়ে।
    """

    chunk: Chunk
    rrf: float
    dense_score: float | None = None
    dense_rank: int | None = None
    sparse_score: float | None = None
    sparse_rank: int | None = None


def reciprocal_rank_fusion(
    dense: list[ScoredChunk],
    sparse: list[ScoredChunk],
    rrf_k: int,
) -> list[Retrieved]:
    """Reciprocal Rank Fusion, preserving every retriever's verdict.

    The provenance kept here — which retriever found a chunk, at what
    rank, with what score — is what makes the ablation able to
    attribute a gain to a component, and what lets the Retrieval Lab
    distinguish three genuinely different bugs:

        never retrieved          → the corpus or the chunking is wrong
        retrieved, ranked badly  → the reranker or the fusion is wrong
        retrieved well, ignored  → the prompt or the model is wrong

    Those have three different fixes, and without provenance they are
    indistinguishable from "the answer was bad".
    """
    entries: dict[str, _Accumulator] = {}

    for rank, (chunk, score) in enumerate(dense, start=1):
        entries[chunk.chunk_id] = _Accumulator(
            chunk=chunk,
            rrf=1.0 / (rrf_k + rank),
            dense_score=score,
            dense_rank=rank,
        )

    for rank, (chunk, score) in enumerate(sparse, start=1):
        existing = entries.get(chunk.chunk_id)
        contribution = 1.0 / (rrf_k + rank)
        if existing is not None:
            # Found by both: the two contributions add, which is
            # precisely how RRF rewards agreement.
            existing.rrf += contribution
            existing.sparse_score = score
            existing.sparse_rank = rank
        else:
            entries[chunk.chunk_id] = _Accumulator(
                chunk=chunk,
                rrf=contribution,
                sparse_score=score,
                sparse_rank=rank,
            )

    fused = [
        Retrieved(
            chunk=entry.chunk,
            score=entry.rrf,
            rrf_score=entry.rrf,
            dense_score=entry.dense_score,
            dense_rank=entry.dense_rank,
            sparse_score=entry.sparse_score,
            sparse_rank=entry.sparse_rank,
            retrieval_method=RetrievalMethod.HYBRID_RRF,
        )
        for entry in entries.values()
    ]
    fused.sort(key=lambda r: r.score, reverse=True)
    for position, item in enumerate(fused, start=1):
        item.final_rank = position
    return fused
