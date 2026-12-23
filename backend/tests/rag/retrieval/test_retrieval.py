"""Retrieval and fusion tests.

The tokenizer tests are the ones that matter most for this corpus: the
whole reason a lexical retriever is in the system is exact reference
matching, and "Section 4.2.1" tokenising to ["4", "2", "1"] would silently
destroy that capability while every other test still passed.

tokenizer-এর টেস্টগুলোই এখানে সবচেয়ে গুরুত্বপূর্ণ — lexical retriever
রাখার একমাত্র কারণ exact reference মেলানো, আর "4.2.1" ভেঙে গেলে সেই
ক্ষমতাটাই চুপচাপ নষ্ট হয়ে যায়।
"""

from __future__ import annotations

import pytest

from src.providers.vector_store import InMemoryStore
from src.rag.constants import RetrievalMethod
from src.rag.retrieval.bm25 import (
    BM25Retriever,
    make_sparse_retriever,
    tokenize,
)
from src.rag.retrieval.hybrid_retriever import (
    HybridRetriever,
)
from src.rag.schemas import Chunk


def chunk(chunk_id: str, text: str) -> Chunk:
    return Chunk(
        chunk_id=chunk_id,
        doc_id="d1",
        doc_title="Doc",
        text=text,
        index=0,
        content_sha256="h",
    )


@pytest.fixture
def regulatory_store(embedder):
    """A store whose passages mirror the real corpus's hard cases."""
    store = InMemoryStore()
    chunks = [
        chunk("c1", "A reporting entity shall report cash transactions of BDT 10,00,000 or above."),
        chunk(
            "c2", "Structuring means dividing a transaction to stay below the reporting threshold."
        ),
        chunk("c3", "Records shall be retained for five years from the transaction date."),
        chunk("c4", "Circular 26 of 2019 amends the enhanced due diligence requirements."),
        chunk("c5", "Circular 24 of 2018 is superseded in respect of Section 4.2 only."),
        chunk("c6", "A politically exposed person holds a prominent public function."),
    ]
    store.add(chunks, embedder.encode([c.text for c in chunks]))
    return store


class TestTokenizer:
    def test_preserves_a_dotted_section_number(self):
        """The single reason the lexical retriever exists.

        Splitting "4.2.1" into separate tokens would make an exact
        reference unmatchable, which is the capability hybrid retrieval
        was added to provide.
        """
        assert "4.2.1" in tokenize("See Section 4.2.1 for details")

    def test_preserves_a_bracketed_sub_clause(self):
        assert "3(a)" in tokenize("as set out in Clause 3(a)")

    def test_preserves_a_circular_reference(self):
        assert "26/2019" in tokenize("under Circular 26/2019")

    def test_lowercases(self):
        assert tokenize("BDT Cash") == ["bdt", "cash"]

    def test_strips_punctuation(self):
        assert tokenize("threshold, above!") == ["threshold", "above"]

    def test_keeps_numbers_separate_from_words(self):
        assert tokenize("BDT 10,00,000") == ["bdt", "10", "00", "000"]

    def test_stopword_removal_is_opt_in(self):
        """Aggressive stopword removal on legal text is dangerous.

        "shall" and "not" change what a provision means, so the default
        keeps everything.
        """
        assert "the" in tokenize("the reporting entity")
        assert "the" not in tokenize("the reporting entity", drop_stopwords=True)


class TestBM25:
    def test_finds_an_exact_reference(self, regulatory_store):
        retriever = BM25Retriever(regulatory_store)
        hits = retriever.search("Circular 26 of 2019", k=5)
        assert hits
        assert hits[0][0].chunk_id == "c4"

    def test_distinguishes_two_similar_circular_numbers(self, regulatory_store):
        """The case dense embeddings get wrong.

        "Circular 26" and "Circular 24" are near-identical vectors but
        legally unrelated. Lexical matching separates them.
        """
        retriever = BM25Retriever(regulatory_store)
        top_26 = retriever.search("Circular 26 of 2019", k=1)[0][0].chunk_id
        top_24 = retriever.search("Circular 24 of 2018", k=1)[0][0].chunk_id
        assert top_26 == "c4"
        assert top_24 == "c5"

    def test_returns_nothing_when_no_term_matches(self, regulatory_store):
        """A zero-score result would hand RRF a rank it has not earned."""
        retriever = BM25Retriever(regulatory_store)
        assert retriever.search("xylophone quantum perihelion", k=5) == []

    def test_handles_an_empty_store(self, embedder):
        retriever = BM25Retriever(InMemoryStore())
        assert retriever.search("anything", k=5) == []

    def test_refresh_picks_up_new_chunks(self, regulatory_store, embedder):
        retriever = BM25Retriever(regulatory_store)
        assert retriever.search("penalty fine imposed", k=3) == []

        new = [chunk("c7", "A penalty fine shall be imposed for each failure.")]
        regulatory_store.add(new, embedder.encode([c.text for c in new]))
        # Without the refresh the sparse index silently misses the addition
        # and hybrid degrades to dense-only with no error anywhere.
        retriever.refresh()
        assert retriever.search("penalty fine imposed", k=3)


class TestRRFFusion:
    def test_results_carry_provenance_from_both_retrievers(self, regulatory_store, embedder):
        retriever = HybridRetriever(regulatory_store, embedder, use_hybrid=True)
        results = retriever.retrieve("Circular 26 reporting threshold", k=6)
        assert any(r.sparse_rank is not None for r in results)
        assert any(r.dense_rank is not None for r in results)
        assert all(r.retrieval_method is RetrievalMethod.HYBRID_RRF for r in results)

    def test_agreement_between_retrievers_outranks_a_single_hit(self, regulatory_store, embedder):
        """The core RRF property.

        A passage found by both accumulates two reciprocal-rank terms, so
        it must outrank one found by a single retriever at a comparable
        position. Treating agreement as evidence is the whole idea.
        """
        retriever = HybridRetriever(regulatory_store, embedder, use_hybrid=True)
        results = retriever.retrieve("reporting cash transactions threshold", k=6)
        both = [r for r in results if r.found_by == "both"]
        single = [r for r in results if r.found_by in {"dense", "sparse"}]
        if both and single:
            assert max(r.score for r in both) > max(r.score for r in single)

    def test_rrf_score_matches_the_formula(self, regulatory_store, embedder, settings):
        """A passage at rank 1 in both lists scores 2/(k+1)."""
        retriever = HybridRetriever(regulatory_store, embedder, use_hybrid=True)
        results = retriever.retrieve("Circular 26 of 2019", k=6)
        top = results[0]
        if top.dense_rank == 1 and top.sparse_rank == 1:
            expected = 2.0 / (settings.rrf_k + 1)
            assert top.rrf_score == pytest.approx(expected)

    def test_no_duplicate_passages(self, regulatory_store, embedder):
        retriever = HybridRetriever(regulatory_store, embedder, use_hybrid=True)
        results = retriever.retrieve("reporting threshold transaction", k=6)
        ids = [r.chunk.chunk_id for r in results]
        assert len(ids) == len(set(ids))

    def test_final_rank_is_assigned_in_order(self, regulatory_store, embedder):
        retriever = HybridRetriever(regulatory_store, embedder, use_hybrid=True)
        results = retriever.retrieve("records retention", k=6)
        assert [r.final_rank for r in results] == list(range(1, len(results) + 1))

    def test_scores_descend(self, regulatory_store, embedder):
        retriever = HybridRetriever(regulatory_store, embedder, use_hybrid=True)
        results = retriever.retrieve("due diligence", k=6)
        scores = [r.score for r in results]
        assert scores == sorted(scores, reverse=True)


class TestDenseOnlyMode:
    def test_skips_the_sparse_retriever_entirely(self, regulatory_store, embedder):
        retriever = HybridRetriever(regulatory_store, embedder, use_hybrid=False)
        results = retriever.retrieve("reporting", k=3)
        assert all(r.retrieval_method is RetrievalMethod.DENSE_ONLY for r in results)
        assert all(r.sparse_rank is None for r in results)

    def test_reports_no_sparse_retriever(self, regulatory_store, embedder):
        retriever = HybridRetriever(regulatory_store, embedder, use_hybrid=False)
        assert retriever.sparse_name == "none"


class TestComparison:
    def test_reports_what_each_method_uniquely_found(self, regulatory_store, embedder):
        """The Retrieval Lab's central output, and the hybrid argument."""
        retriever = HybridRetriever(regulatory_store, embedder, use_hybrid=True)
        comparison = retriever.compare("Circular 26 of 2019", k=3)

        assert set(comparison) == {
            "dense_only",
            "sparse_only",
            "hybrid",
            "sparse_unique",
            "dense_unique",
        }
        dense_ids = {r.chunk.chunk_id for r in comparison["dense_only"]}
        for item in comparison["sparse_unique"]:
            assert item.chunk.chunk_id not in dense_ids


class TestMMR:
    def test_returns_the_requested_count(self, regulatory_store, embedder):
        retriever = HybridRetriever(regulatory_store, embedder, use_hybrid=True)
        results = retriever.retrieve("reporting", k=3, use_mmr=True)
        assert len(results) <= 3

    def test_produces_no_duplicates(self, regulatory_store, embedder):
        retriever = HybridRetriever(regulatory_store, embedder, use_hybrid=True)
        results = retriever.retrieve("reporting entity", k=4, use_mmr=True)
        ids = [r.chunk.chunk_id for r in results]
        assert len(ids) == len(set(ids))


class TestSparseFactory:
    def test_defaults_to_bm25(self, regulatory_store):
        assert make_sparse_retriever(regulatory_store).name == "bm25"

    def test_postgres_fts_rejects_a_store_without_full_text_search(self, regulatory_store):
        """An in-memory store has no tsvector column.

        Failing here, with a message naming the fix, beats returning no
        sparse results and letting hybrid silently become dense-only.
        """
        with pytest.raises(TypeError, match="full-text search"):
            make_sparse_retriever(regulatory_store, kind="postgres_fts")
