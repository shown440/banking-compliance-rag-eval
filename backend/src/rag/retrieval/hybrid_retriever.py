"""The hybrid retriever: runs each stage and fuses their rankings.

This module **orchestrates**; it does not calculate. Dense search lives in
:mod:`~src.rag.retrieval.semantic_search`, lexical search in
:mod:`~src.rag.retrieval.bm25`, rank fusion in
:mod:`~src.rag.retrieval.rrf` and diversification in
:mod:`~src.rag.retrieval.mmr`. Each of those is a pure function or a
self-contained retriever, testable on its own.

এই মডিউল শুধু সাজায়, হিসাব করে না — প্রতিটা হিসাব নিজের মডিউলে, আলাদাভাবে
পরীক্ষাযোগ্য।

Why hybrid is not optional on regulatory text
─────────────────────────────────────────────
    "Circular 26 of 2019" and "Circular 24 of 2018" sit almost on top of
    each other in embedding space, because the semantic distance between
    two circular numbers is nearly nil. The LEGAL distance is total — one
    supersedes the other.

Dense retrieval misses that; lexical retrieval gets it exactly. Lexical
retrieval in turn has no notion of synonymy. Both run, and their rankings
are fused. The ablation quantifies what that is worth rather than
asserting it.
"""

from __future__ import annotations

from src.common.logging import get_logger
from src.config import Settings, get_settings
from src.constants import MMR_CANDIDATE_MULTIPLIER
from src.llm.embeddings import Embedder
from src.providers.vector_store.base import ScoredChunk, VectorStore
from src.rag.constants import RetrievalMethod
from src.rag.retrieval.bm25 import SparseRetriever, make_sparse_retriever
from src.rag.retrieval.mmr import maximal_marginal_relevance
from src.rag.retrieval.rrf import reciprocal_rank_fusion
from src.rag.retrieval.semantic_search import as_retrieved, dense_search
from src.rag.schemas import Retrieved

log = get_logger(__name__)


class HybridRetriever:
    """Dense + sparse retrieval with RRF fusion and optional MMR."""

    def __init__(
        self,
        store: VectorStore,
        embedder: Embedder | None = None,
        *,
        use_hybrid: bool | None = None,
        sparse: SparseRetriever | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.store = store
        self.embedder = embedder or Embedder(settings=self.settings)
        self.use_hybrid = self.settings.use_hybrid if use_hybrid is None else use_hybrid
        self._sparse: SparseRetriever | None = None
        if self.use_hybrid:
            self._sparse = sparse or make_sparse_retriever(store)

    @property
    def sparse_name(self) -> str:
        return self._sparse.name if self._sparse else "none"

    def refresh(self) -> None:
        """Rebuild the sparse index after the corpus changes."""
        if self._sparse is not None:
            self._sparse.refresh()

    # ── Individual retrievers ────────────────────────────────────────

    def dense_search(self, query: str, k: int) -> list[ScoredChunk]:
        return dense_search(self.store, self.embedder, query, k)

    def sparse_search(self, query: str, k: int) -> list[ScoredChunk]:
        return self._sparse.search(query, k) if self._sparse else []

    # ── Stage wrappers ───────────────────────────────────────────────
    #
    # These keep the retriever's public surface intact while the
    # calculations themselves live in their own modules. Each is a single
    # delegation, so there is no second implementation to drift.

    def _fuse(self, dense: list[ScoredChunk], sparse: list[ScoredChunk]) -> list[Retrieved]:
        return reciprocal_rank_fusion(dense, sparse, self.settings.rrf_k)

    def mmr(
        self, query: str, candidates: list[Retrieved], k: int, lam: float | None = None
    ) -> list[Retrieved]:
        return maximal_marginal_relevance(
            self.embedder,
            query,
            candidates,
            k,
            self.settings.mmr_lambda if lam is None else lam,
        )

    # ── Public API ───────────────────────────────────────────────────

    def retrieve(
        self, query: str, k: int | None = None, use_mmr: bool | None = None
    ) -> list[Retrieved]:
        """Retrieve candidates for a query.

        Returns the fused candidate pool, NOT the final context. Reranking
        happens one layer up in the pipeline, because the ablation needs to
        measure retrieval with and without it.
        """
        k = k or self.settings.retrieval_top_k
        use_mmr = self.settings.use_mmr if use_mmr is None else use_mmr

        if not self.use_hybrid:
            results = as_retrieved(self.dense_search(query, k), RetrievalMethod.DENSE_ONLY)
            if use_mmr:
                results = self.mmr(query, results, k)
            return results

        # Each retriever is asked for k candidates, not k/2. Fusion needs
        # depth from both sides: a chunk at dense rank 18 that is sparse
        # rank 1 should surface, and it cannot if dense only returned 10.
        dense = self.dense_search(query, k)
        sparse = self.sparse_search(query, k)
        fused = self._fuse(dense, sparse)

        if use_mmr:
            fused = self.mmr(query, fused[: k * MMR_CANDIDATE_MULTIPLIER], k)
            for position, item in enumerate(fused, start=1):
                item.final_rank = position

        return fused[:k]

    def retrieve_dense_only(self, query: str, k: int) -> list[Retrieved]:
        """Dense results alone — for the Retrieval Lab's comparison view."""
        return as_retrieved(self.dense_search(query, k), RetrievalMethod.DENSE_ONLY)

    def retrieve_sparse_only(self, query: str, k: int) -> list[Retrieved]:
        """Sparse results alone — for the Retrieval Lab's comparison view."""
        return as_retrieved(self.sparse_search(query, k), RetrievalMethod.SPARSE_ONLY)

    def compare(self, query: str, k: int) -> dict[str, list[Retrieved]]:
        """All three rankings for one query, plus what each method uniquely found.

        This is the demonstration that makes the hybrid design argument
        concrete instead of theoretical: on a query like "Circular 26", the
        passages only the sparse retriever found are exactly the ones
        containing that exact reference.
        """
        dense = self.retrieve_dense_only(query, k)
        sparse = self.retrieve_sparse_only(query, k)
        hybrid = self.retrieve(query, k)

        dense_ids = {r.chunk.chunk_id for r in dense}
        sparse_ids = {r.chunk.chunk_id for r in sparse}

        return {
            "dense_only": dense,
            "sparse_only": sparse,
            "hybrid": hybrid,
            "sparse_unique": [r for r in sparse if r.chunk.chunk_id not in dense_ids],
            "dense_unique": [r for r in dense if r.chunk.chunk_id not in sparse_ids],
        }
