"""RAGPipeline — the single public entry point.

Every component is injectable through the constructor, and that is not
generic good practice, it is a hard requirement of the ablation study:
comparing six configurations means varying one component while holding
every other one fixed. A pipeline that constructs its own collaborators
cannot be ablated, and a RAG system that cannot be ablated cannot tell you
which of its parts is earning its place.

    ingest:  load → chunk → embed → index → refresh sparse index
    query:   retrieve (dense + sparse → RRF) → rerank → generate

প্রতিটা অংশ constructor দিয়ে বদলানো যায় — ablation-এর জন্য এটা বাধ্যতামূলক,
কারণ একটা অংশ বদলে বাকি সব এক রেখে তুলনা করতে হয়।
"""

from __future__ import annotations

import statistics
import time
from pathlib import Path

from src.common.hashing import cache_key
from src.common.logging import get_logger
from src.common.metrics import (
    OUTCOME_ABSTAINED,
    OUTCOME_ANSWERED,
    STAGE_GENERATE,
    STAGE_RERANK,
    STAGE_RETRIEVE,
    ask_outcomes,
    observe_stage,
)
from src.config import Settings, get_settings
from src.exceptions import EmptyIndexError
from src.llm.client import LLMClient
from src.llm.embeddings import Embedder
from src.llm.model_loader import build_generator
from src.llm.reranker import RerankerProtocol, make_reranker
from src.providers.vector_store.base import VectorStore
from src.rag.constants import ChunkingStrategy
from src.rag.extraction import is_synthetic, load_corpus
from src.rag.generation.schemas import Answer
from src.rag.generation.service import AnswerGenerator
from src.rag.preprocessing import QueryRewriter, RewrittenQuery
from src.rag.retrieval.hybrid_retriever import HybridRetriever
from src.rag.schemas import Chunk, IngestStats, Retrieved
from src.rag.semantic.chunks import chunk_corpus

log = get_logger(__name__)


class RAGPipeline:
    """Ingestion, retrieval and generation behind one object."""

    def __init__(
        self,
        store: VectorStore,
        *,
        embedder: Embedder | None = None,
        retriever: HybridRetriever | None = None,
        reranker: RerankerProtocol | None = None,
        generator: AnswerGenerator | None = None,
        llm_client: LLMClient | None = None,
        use_hybrid: bool | None = None,
        use_rerank: bool | None = None,
        use_mmr: bool | None = None,
        chunking_strategy: str | ChunkingStrategy | None = None,
        final_top_k: int | None = None,
        retrieval_top_k: int | None = None,
        query_rewrite: str | None = None,
        enable_generation: bool = True,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.store = store

        self.use_hybrid = self.settings.use_hybrid if use_hybrid is None else use_hybrid
        self.use_rerank = self.settings.use_rerank if use_rerank is None else use_rerank
        self.use_mmr = self.settings.use_mmr if use_mmr is None else use_mmr
        self.chunking_strategy = ChunkingStrategy(
            str(chunking_strategy or self.settings.chunking_strategy)
        )
        self.final_top_k = final_top_k or self.settings.final_top_k
        self.retrieval_top_k = retrieval_top_k or self.settings.retrieval_top_k

        self.embedder = embedder or Embedder(settings=self.settings)
        self.retriever = retriever or HybridRetriever(
            store,
            self.embedder,
            use_hybrid=self.use_hybrid,
            settings=self.settings,
        )
        self.reranker = reranker or make_reranker(self.use_rerank, self.settings)

        self.generator: AnswerGenerator | None = None
        rewrite_client: LLMClient | None = None
        if enable_generation and self.settings.llm_enabled:
            client = llm_client or build_generator(self.settings)
            rewrite_client = client
            self.generator = generator or AnswerGenerator(client, self.settings)

        # The rewriter shares the generator's client rather than opening a
        # second one: HyDE and generation talk to the same model, and two
        # clients would mean two connection pools and two cost ledgers for
        # one logical dependency.
        #
        # একই client — দুটো আলাদা হলে খরচের হিসাবও দুই জায়গায় ভাগ হয়ে যেত।
        self.query_rewrite = query_rewrite or self.settings.query_rewrite
        self.rewriter = QueryRewriter(
            self.query_rewrite,
            client=rewrite_client,
            max_tokens=self.settings.hyde_max_tokens,
        )

    # ── Ingestion ────────────────────────────────────────────────────

    def ingest_directory(
        self, directory: str | Path | None = None, *, reset: bool = False
    ) -> IngestStats:
        """Load, chunk, embed and index a directory of documents."""
        started = time.perf_counter()
        documents = load_corpus(directory)
        chunks = chunk_corpus(
            documents,
            self.chunking_strategy,
            self.settings.chunk_size,
            self.settings.chunk_overlap,
        )
        stats = self._index(chunks, documents_loaded=len(documents), reset=reset, started=started)
        stats.warnings.extend(
            f"{doc.metadata['warning']} ({doc.metadata.get('filename')})"
            for doc in documents
            if doc.metadata.get("warning")
        )
        if any(is_synthetic(doc) for doc in documents):
            stats.warnings.append(
                "Corpus contains SYNTHETIC documents — fabricated for "
                "demonstration. Do not present answers from them as real "
                "regulatory guidance."
            )
        return stats

    def ingest_chunks(self, chunks: list[Chunk], *, reset: bool = False) -> IngestStats:
        """Index pre-built chunks. Used by the ablation harness."""
        return self._index(
            chunks,
            documents_loaded=len({c.doc_id for c in chunks}),
            reset=reset,
            started=time.perf_counter(),
        )

    def _index(
        self, chunks: list[Chunk], *, documents_loaded: int, reset: bool, started: float
    ) -> IngestStats:
        if not chunks:
            raise ValueError("Nothing to index — chunking produced no chunks.")

        # Verified before the first vector is written. A dimension mismatch
        # discovered after indexing means the whole corpus must be redone.
        self.embedder.verify_dimension()

        if reset:
            self.store.reset()

        hits_before = self.embedder.cache_stats()["hits"]
        vectors = self.embedder.encode([c.text for c in chunks])
        reused = int(self.embedder.cache_stats()["hits"]) - int(hits_before)

        written = self.store.add(chunks, vectors)
        # The sparse index is built from the store's contents, so it must
        # be rebuilt AFTER the write. Forgetting this is a silent failure:
        # dense retrieval works, sparse returns nothing, and hybrid
        # quietly degrades to dense-only.
        self.retriever.refresh()
        self.embedder.save_cache()

        lengths = [c.char_count for c in chunks]
        stats = IngestStats(
            documents_loaded=documents_loaded,
            chunks_created=len(chunks),
            chunks_embedded=written,
            chunks_reused_from_cache=reused,
            strategy=self.chunking_strategy,
            mean_chunk_chars=int(statistics.mean(lengths)),
            median_chunk_chars=int(statistics.median(lengths)),
            embedding_model=self.embedder.model_name,
            embedding_dim=self.embedder.dim,
            total_chunks_in_store=self.store.count(),
            duration_seconds=round(time.perf_counter() - started, 2),
        )
        log.info(
            "Ingested %d documents → %d chunks (%d reused from cache) in %.1fs",
            documents_loaded,
            len(chunks),
            reused,
            stats.duration_seconds,
        )
        return stats

    # ── Query ────────────────────────────────────────────────────────

    def rewrite(self, question: str) -> RewrittenQuery:
        """Apply the configured query rewriting. Never raises.

        Exposed rather than kept private because the Retrieval Lab shows
        the searched-for text next to the asked question: a rewriting
        stage that changes results invisibly is a stage nobody can debug.
        """
        return self.rewriter.rewrite(question)

    def retrieve(self, question: str, k: int | None = None) -> list[Retrieved]:
        """Retrieve then rerank. Returns the final context passages.

        Reranking scores against the **original** question, not the
        rewritten text. The rewrite exists to find candidates; the
        cross-encoder's job is to judge them against what was actually
        asked, and judging against a hypothetical passage would score
        similarity to a guess.

        rerank হয় আসল প্রশ্নের বিপরীতে — rewrite শুধু candidate খুঁজতে।
        """
        if self.store.count() == 0:
            raise EmptyIndexError
        rewritten = self.rewrite(question)
        with observe_stage(STAGE_RETRIEVE):
            candidates = self.retriever.retrieve(
                rewritten.text, self.retrieval_top_k, use_mmr=self.use_mmr
            )
        with observe_stage(STAGE_RERANK):
            return self.reranker.rerank(question, candidates, k or self.final_top_k)

    def retrieve_raw(self, question: str, k: int | None = None) -> list[Retrieved]:
        """Fused candidates without reranking.

        Used by the harness to measure the retrieval ceiling: Recall@20
        before reranking is the upper bound on what reranking could
        possibly deliver, and a reranker cannot be blamed for a chunk that
        was never retrieved.
        """
        if self.store.count() == 0:
            raise EmptyIndexError
        rewritten = self.rewrite(question)
        return self.retriever.retrieve(
            rewritten.text, k or self.retrieval_top_k, use_mmr=self.use_mmr
        )

    def ask(self, question: str) -> Answer:
        """Full RAG answer with citations. May abstain."""
        if self.generator is None:
            raise RuntimeError(
                "Generation is disabled on this pipeline instance "
                "(enable_generation=False, or LLM_ENABLED=false)."
            )

        started = time.perf_counter()
        retrieved = self.retrieve(question)
        retrieval_ms = (time.perf_counter() - started) * 1000

        with observe_stage(STAGE_GENERATE):
            answer = self.generator.generate(question, retrieved)
        answer.retrieval_ms = round(retrieval_ms, 2)
        answer.total_ms = round((time.perf_counter() - started) * 1000, 2)

        # Counted here rather than in the route, because `ask` is reached
        # from the API, the CLI and the evaluation harness, and an
        # abstention rate that only counted HTTP traffic would describe a
        # different population than the one the harness reports.
        #
        # route-এ নয়, এখানেই গোনা হয় — কারণ API, CLI আর harness তিনটেই এই
        # পথেই আসে।
        ask_outcomes.labels(
            outcome=OUTCOME_ABSTAINED if answer.abstained else OUTCOME_ANSWERED
        ).inc()
        return answer

    def compare_retrievers(self, question: str, k: int | None = None) -> dict:
        """Dense, sparse and hybrid rankings side by side."""
        if self.store.count() == 0:
            raise EmptyIndexError
        return self.retriever.compare(question, k or self.retrieval_top_k)

    # ── Introspection ────────────────────────────────────────────────

    def config_dict(self) -> dict:
        """The exact configuration, recorded with every evaluation result.

        A metric without its configuration is not a result, and two runs
        are only comparable if what differed between them is known. This
        dictionary is stored on every eval row and returned by ``/config``.
        """
        return {
            "chunking_strategy": str(self.chunking_strategy),
            "chunk_size": self.settings.chunk_size,
            "chunk_overlap": self.settings.chunk_overlap,
            "section_max_chars": self.settings.section_max_chars,
            "use_hybrid": self.use_hybrid,
            "sparse_retriever": self.retriever.sparse_name,
            "rrf_k": self.settings.rrf_k,
            "use_rerank": self.use_rerank,
            "reranker_model": self.reranker.model_name,
            "use_mmr": self.use_mmr,
            "mmr_lambda": self.settings.mmr_lambda if self.use_mmr else None,
            "retrieval_top_k": self.retrieval_top_k,
            "final_top_k": self.final_top_k,
            "embedding_provider": self.settings.embedding_provider,
            "embedding_model": self.embedder.model_name,
            "embedding_dim": self.embedder.dim,
            "vector_store": self.store.kind,
            "min_context_score": self.settings.min_context_score,
            "generator": self.generator.client.label if self.generator else None,
        }

    def config_fingerprint(self) -> str:
        """Short hash of :meth:`config_dict`, for grouping comparable runs."""
        return cache_key(self.config_dict())[:16]

    @property
    def chunk_count(self) -> int:
        return self.store.count()

    @property
    def document_count(self) -> int:
        return self.store.document_count()
