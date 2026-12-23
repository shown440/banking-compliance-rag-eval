"""Every vector-store adapter must behave identically.

The point of a `VectorStore` Protocol with three implementations is that
the retrieval layer cannot tell them apart. An abstraction with one tested
implementation has not been tested as an abstraction at all — so the
contract tests below run against **each** store, and the Chroma adapter is
included because ADR 0001 claims it is "fully wired and tested". A claim
in a design document that no test supports is exactly the kind of thing
this project exists to argue against.

তিনটে implementation একইভাবে কাজ করতে হবে — নইলে Protocol রাখার কোনো মানে
নেই। ADR-এ লেখা আছে Chroma adapter পরীক্ষিত, তাই সেটা সত্যি হওয়া দরকার;
design doc-এ লেখা দাবি যেটার পেছনে কোনো টেস্ট নেই, সেটাই এই প্রজেক্ট
যার বিরুদ্ধে দাঁড়িয়ে আছে।

Orientation matters most: every store must return **similarity**, higher
is better. Chroma and pgvector both return a DISTANCE natively, and an
adapter that forgot to invert it would silently rank every result
backwards while raising nothing.
"""

from __future__ import annotations

import numpy as np
import pytest

from src.providers.vector_store import InMemoryStore, make_store
from src.providers.vector_store.base import SupportsSparseSearch, VectorStore
from src.rag.schemas import Chunk

chromadb = pytest.importorskip("chromadb", reason="the [chroma] extra is not installed")


def make_chunk(chunk_id: str, text: str, doc_id: str = "doc000000001") -> Chunk:
    return Chunk(
        chunk_id=chunk_id,
        doc_id=doc_id,
        doc_title="Test Guidelines",
        text=text,
        index=int(chunk_id[-1]) if chunk_id[-1].isdigit() else 0,
        section="4.1",
        page=17,
        content_sha256="hash",
    )


SAMPLE = [
    make_chunk("doc000000001:s0001", "Report cash transactions of BDT 10,00,000 or above."),
    make_chunk("doc000000001:s0002", "Structuring means splitting a transaction."),
    make_chunk("doc000000001:s0003", "Records shall be retained for five years."),
    make_chunk("doc000000002:s0001", "Circular 26 of 2019 amends due diligence.", "doc000000002"),
]


@pytest.fixture(params=["memory", "chroma"])
def store(request, tmp_path, embedder, monkeypatch):
    """One populated store per adapter, so the tests below run on both."""
    if request.param == "chroma":
        # An isolated directory per test, so one test's collection cannot
        # leak into the next.
        monkeypatch.setenv("CHROMA_PATH", str(tmp_path / "chroma"))
        from src.config import get_settings

        get_settings.cache_clear()
        built = make_store("chroma")
        built.reset()
    else:
        built = make_store("memory")

    built.add(SAMPLE, embedder.encode([c.text for c in SAMPLE]))
    return built


class TestProtocolConformance:
    def test_satisfies_the_protocol(self, store):
        assert isinstance(store, VectorStore)

    def test_reports_its_kind(self, store):
        assert store.kind in {"memory", "chroma"}

    def test_only_pgvector_offers_sparse_search(self, store):
        """A capability, not part of the main contract.

        Forcing every store to implement full-text search would be a tax
        paid for nothing — an in-process BM25 index is a perfectly good
        sparse retriever at this scale.
        """
        assert not isinstance(store, SupportsSparseSearch)


class TestCounting:
    def test_counts_chunks(self, store):
        assert store.count() == len(SAMPLE)

    def test_counts_distinct_documents(self, store):
        assert store.document_count() == 2

    def test_lists_every_chunk_id(self, store):
        assert store.all_chunk_ids() == {c.chunk_id for c in SAMPLE}


class TestRoundTrip:
    def test_preserves_every_field_needed_for_a_citation(self, store):
        """A citation is the whole promise of this system.

        Chroma cannot store `None` or nested values, so its adapter maps
        a missing page to -1 and a missing section to "". Those sentinels
        must never escape the adapter.
        """
        retrieved = store.get("doc000000001:s0001")
        assert retrieved is not None
        assert retrieved.chunk_id == "doc000000001:s0001"
        assert retrieved.doc_id == "doc000000001"
        assert retrieved.doc_title == "Test Guidelines"
        assert retrieved.section == "4.1"
        assert retrieved.page == 17
        assert "10,00,000" in retrieved.text
        assert retrieved.citation == "Test Guidelines — §4.1 — p.17"

    def test_returns_none_for_an_unknown_id(self, store):
        assert store.get("doc000000009:s9999") is None

    def test_all_chunks_returns_them_all(self, store):
        assert len(store.all_chunks()) == len(SAMPLE)


class TestDenseSearch:
    def test_returns_similarity_not_distance(self, store, embedder):
        """The orientation every adapter must agree on: higher is better.

        Chroma and pgvector both return a DISTANCE natively. An adapter
        that forgot to invert it would rank every result backwards while
        raising nothing at all.
        """
        results = store.search_dense(embedder.encode_one("cash transaction threshold"), 4)
        assert results
        scores = [score for _chunk, score in results]
        assert scores == sorted(scores, reverse=True)

    def test_scores_are_in_the_cosine_range(self, store, embedder):
        results = store.search_dense(embedder.encode_one("retention"), 4)
        for _chunk, score in results:
            assert -1.01 <= score <= 1.01

    def test_respects_k(self, store, embedder):
        results = store.search_dense(embedder.encode_one("reporting"), 2)
        assert len(results) <= 2

    def test_k_larger_than_the_corpus_is_safe(self, store, embedder):
        results = store.search_dense(embedder.encode_one("reporting"), 999)
        assert len(results) == len(SAMPLE)

    def test_an_identical_query_ranks_its_own_passage_first(self, store, embedder):
        """A sanity check on the whole embed-store-search path.

        If a passage does not rank first against its own exact text, the
        vectors are not round-tripping — which no other assertion here
        would catch.
        """
        target = SAMPLE[2]
        results = store.search_dense(embedder.encode_one(target.text), 1)
        assert results[0][0].chunk_id == target.chunk_id


class TestIdempotence:
    def test_re_adding_does_not_duplicate(self, store, embedder):
        """Re-ingesting an unchanged corpus must be a no-op.

        A duplicated chunk would also be counted twice by precision,
        quietly flattering the metrics.
        """
        before = store.count()
        store.add(SAMPLE, embedder.encode([c.text for c in SAMPLE]))
        assert store.count() == before

    def test_re_adding_updates_the_text(self, store, embedder):
        amended = make_chunk("doc000000001:s0001", "AMENDED: the threshold is now BDT 20,00,000.")
        store.add([amended], embedder.encode([amended.text]))
        assert "AMENDED" in store.get("doc000000001:s0001").text
        assert store.count() == len(SAMPLE)


class TestReset:
    def test_removes_everything(self, store):
        store.reset()
        assert store.count() == 0
        assert store.all_chunk_ids() == set()

    def test_is_usable_after_a_reset(self, store, embedder):
        store.reset()
        store.add(SAMPLE[:2], embedder.encode([c.text for c in SAMPLE[:2]]))
        assert store.count() == 2


class TestEmptyStore:
    def test_searching_an_empty_store_returns_nothing(self, embedder):
        """Must not raise. An empty index is a state, not an error."""
        empty = InMemoryStore()
        assert empty.search_dense(embedder.encode_one("anything"), 5) == []
        assert empty.count() == 0
        assert empty.document_count() == 0


class TestMismatchGuards:
    def test_a_chunk_vector_count_mismatch_is_rejected(self, embedder):
        """A misalignment here attaches every vector to the wrong passage —
        silently, and every downstream metric would be meaningless."""
        store = InMemoryStore()
        with pytest.raises(ValueError, match="mismatch"):
            store.add(SAMPLE, embedder.encode([SAMPLE[0].text]))

    def test_adding_nothing_is_a_no_op(self, embedder):
        store = InMemoryStore()
        assert store.add([], np.zeros((0, 384), dtype=np.float32)) == 0


class TestFactory:
    def test_pgvector_without_a_session_names_the_fix(self):
        from src.exceptions import ConfigurationError

        with pytest.raises(ConfigurationError, match="needs a database session"):
            make_store("pgvector")

    def test_an_unknown_kind_is_rejected(self):
        from src.exceptions import ConfigurationError

        with pytest.raises(ConfigurationError, match="Unknown VECTOR_STORE"):
            make_store("qdrant")
