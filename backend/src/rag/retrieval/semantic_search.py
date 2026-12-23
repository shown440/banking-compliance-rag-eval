"""Dense retrieval: embed the query, ask the store for nearest neighbours.

Dense search is its own stage rather than a method hidden inside a
vector-store client, because the ablation has to be able to run it alone.
"Dense only" is the baseline every other configuration is measured
against, so it needs to be callable without constructing a hybrid
retriever.

dense search আলাদা stage, কারণ ablation-এ একে একা চালাতে হয় — এটাই সেই
baseline যার সাথে বাকি সব তুলনা হয়।

The store holds the index and the embedder holds the model; neither knows
about the other, and this function is the only place they meet.
"""

from __future__ import annotations

from src.llm.embeddings import Embedder
from src.providers.vector_store.base import ScoredChunk, VectorStore
from src.rag.constants import RetrievalMethod
from src.rag.schemas import Retrieved


def dense_search(store: VectorStore, embedder: Embedder, query: str, k: int) -> list[ScoredChunk]:
    """The k nearest chunks to ``query`` by cosine similarity."""
    return store.search_dense(embedder.encode_one(query), k)


def as_retrieved(scored: list[ScoredChunk], method: RetrievalMethod) -> list[Retrieved]:
    """Wrap a single retriever's output in the cross-stage contract.

    Written once and shared by the dense-only, sparse-only and
    no-hybrid paths. Those three built the same object from the same
    fields in three places before; a change to provenance had to be made
    three times, and missing one would have silently mislabelled which
    retriever found a passage — exactly the information the ablation
    depends on.

    তিন জায়গায় একই জিনিস বানানো হতো — একটায় বদল ভুলে গেলে provenance ভুল
    হয়ে যেত, আর ablation ঠিক সেই তথ্যের উপরেই দাঁড়িয়ে।
    """
    dense = method is RetrievalMethod.DENSE_ONLY
    return [
        Retrieved(
            chunk=chunk,
            score=score,
            dense_score=score if dense else None,
            dense_rank=rank if dense else None,
            sparse_score=None if dense else score,
            sparse_rank=None if dense else rank,
            final_rank=rank,
            retrieval_method=method,
        )
        for rank, (chunk, score) in enumerate(scored, start=1)
    ]
