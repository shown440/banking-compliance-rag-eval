"""The answer cache, and the one property that makes it safe.

A cached answer is a claim about regulation produced under a specific
retrieval configuration. Serving it after that configuration changed
would present a figure derived from evidence the system no longer uses —
so the key includes the fingerprint, and ingestion drops everything.

cache-এ থাকা উত্তর একটা নির্দিষ্ট configuration-এ তৈরি। configuration
বদলের পর সেটা পরিবেশন করা মানে এমন প্রমাণ থেকে পাওয়া সংখ্যা দেখানো যা
সিস্টেম আর ব্যবহারই করে না।
"""

from __future__ import annotations

import pytest

from src.common.schemas.base import cacheable_dump
from src.llm.cache import AnswerCache, _BoundedMemoryCache
from src.rag.generation.schemas import Answer, Citation
from src.rag.schemas import Chunk, Retrieved


@pytest.fixture
def cache(settings):
    """Memory-backed: REDIS_ENABLED is false in the unit suite."""
    instance = AnswerCache(settings)
    assert instance.backend == "memory"
    return instance


ANSWER = {"answer": "BDT 15,00,000 [1]", "citations": [{"chunk_id": "abc:s0001"}]}


class TestKeying:
    def test_the_same_question_under_the_same_config_is_one_entry(self, cache, settings):
        first = cache.build_key("What is the threshold?", settings.retrieval_fingerprint(), "m")
        second = cache.build_key(
            "what   is the   THRESHOLD?", settings.retrieval_fingerprint(), "m"
        )
        assert first == second

    def test_a_retrieval_change_makes_every_entry_unreachable(self, cache, settings):
        """The property the whole design rests on.

        Change any retrieval setting and the old answers cannot be found,
        so the system can never serve an answer produced by a
        configuration that has since been edited.
        """
        before = cache.build_key("Question?", settings.retrieval_fingerprint(), "m")
        object.__setattr__(settings, "final_top_k", settings.final_top_k + 1)
        after = cache.build_key("Question?", settings.retrieval_fingerprint(), "m")
        assert before != after

    def test_a_different_generator_is_a_different_entry(self, cache, settings):
        """Two models do not produce interchangeable answers."""
        fingerprint = settings.retrieval_fingerprint()
        assert cache.build_key("Q?", fingerprint, "qwen3:8b") != cache.build_key(
            "Q?", fingerprint, "llama3.1:8b"
        )

    def test_different_questions_stay_different(self, cache, settings):
        """No semantic normalisation is attempted, deliberately: 'CTR
        threshold' and 'cash reporting limit' are different questions."""
        fingerprint = settings.retrieval_fingerprint()
        assert cache.build_key("What is the CTR threshold?", fingerprint, "m") != cache.build_key(
            "What is the cash reporting limit?", fingerprint, "m"
        )


class TestOperations:
    def test_a_stored_answer_comes_back_unchanged(self, cache, settings):
        key = cache.build_key("Q?", settings.retrieval_fingerprint(), "m")
        cache.set(key, ANSWER)
        assert cache.get(key) == ANSWER

    def test_a_miss_is_a_miss_and_is_counted(self, cache):
        assert cache.get("clauselens:answer:absent") is None
        assert cache.stats()["misses"] == 1
        assert cache.stats()["hit_rate"] == 0.0

    def test_hit_rate_reflects_both_outcomes(self, cache, settings):
        key = cache.build_key("Q?", settings.retrieval_fingerprint(), "m")
        cache.set(key, ANSWER)
        cache.get(key)
        cache.get("clauselens:answer:absent")
        assert cache.stats()["hits"] == 1
        assert cache.stats()["hit_rate"] == 0.5

    def test_a_decimal_amount_survives_a_round_trip_as_a_string(self, cache):
        """Money is `Decimal` throughout, and `json` cannot encode one.

        It is stringified rather than coerced to a float: a cached answer
        that said 1500000.0000000001 would be a figure the system never
        produced. A write must also never fail a request that already
        succeeded — the answer exists, and failing here would discard it.
        """
        from decimal import Decimal

        cache.set("clauselens:answer:x", {"unsupported_amounts": [Decimal("1500000.00")]})
        assert cache.get("clauselens:answer:x") == {"unsupported_amounts": ["1500000.00"]}

    def test_a_corrupt_entry_is_discarded_rather_than_served(self, cache):
        """Half-written JSON must not reach a compliance screen."""
        cache._fallback.set("clauselens:answer:bad", "{not json")
        assert cache.get("clauselens:answer:bad") is None

    def test_ingestion_invalidates_everything(self, cache, settings):
        """A new corpus means the previous answers' evidence is gone."""
        for question in ("A?", "B?", "C?"):
            cache.set(cache.build_key(question, settings.retrieval_fingerprint(), "m"), ANSWER)
        assert cache.invalidate_all() == 3
        assert cache.get(cache.build_key("A?", settings.retrieval_fingerprint(), "m")) is None

    def test_reports_which_backend_is_in_use(self, cache):
        """`/health` shows this: a reader must be able to tell whether the
        cache is shared across processes or per-process."""
        assert cache.stats()["backend"] == "memory"
        assert cache.is_reachable() is None  # Redis deliberately disabled


class TestBoundedMemoryCache:
    def test_evicts_the_least_recently_used(self):
        """Unbounded is a memory leak with a friendly name."""
        store = _BoundedMemoryCache(max_entries=2)
        store.set("a", "1")
        store.set("b", "2")
        store.get("a")  # 'a' is now the most recent
        store.set("c", "3")
        assert store.get("b") is None
        assert store.get("a") == "1"
        assert len(store) == 2

    def test_deletes_by_prefix_only(self):
        store = _BoundedMemoryCache()
        store.set("clauselens:answer:1", "x")
        store.set("other:1", "y")
        assert store.delete_prefix("clauselens:answer:") == 1
        assert store.get("other:1") == "y"


class TestRoundTripOfARealAnswer:
    """The cache *hit* path, which a dict-only test cannot cover.

    Bug 18 lived here: `model_dump` emits computed fields, the domain
    models forbid extra fields, so every hit raised 21 validation errors
    and returned 500 while every miss returned 200.
    """

    @staticmethod
    def _answer() -> Answer:
        chunk = Chunk(
            chunk_id="abc123def456:s0001",
            doc_id="abc123def456",
            doc_title="Synthetic AML CFT Guidelines",
            text="Cash transactions of BDT 10,00,000 or above must be reported.",
            index=1,
            section="4.1",
            page=17,
        )
        return Answer(
            question="What is the cash transaction reporting threshold?",
            answer="BDT 10,00,000 or above [1]",
            citations=[
                Citation(
                    marker="[1]",
                    chunk_id=chunk.chunk_id,
                    doc_id=chunk.doc_id,
                    doc_title=chunk.doc_title,
                    section="4.1",
                    page=17,
                )
            ],
            retrieved=[
                Retrieved(chunk=chunk, score=0.031, dense_rank=1, sparse_rank=2, final_rank=1)
            ],
            generator="ollama:qwen3:8b",
            config_fingerprint="0123456789abcdef",
        )

    def test_a_stored_answer_validates_again_when_it_is_read_back(self, cache):
        original = self._answer()
        cache.set("round-trip", cacheable_dump(original))

        restored = Answer.model_validate(cache.get("round-trip"))

        assert restored.answer == original.answer
        assert restored.citations == original.citations
        assert restored.retrieved[0].chunk.chunk_id == original.retrieved[0].chunk.chunk_id

    def test_computed_fields_are_absent_from_the_stored_payload(self):
        """They are derived, so storing them only creates a way to fail."""
        stored = cacheable_dump(self._answer())

        assert "citation_count" not in stored
        assert "found_by" not in stored["retrieved"][0]
        assert "rank_movement" not in stored["retrieved"][0]
        assert "citation" not in stored["retrieved"][0]["chunk"]
        assert "char_count" not in stored["retrieved"][0]["chunk"]

    def test_the_computed_fields_come_back_on_validation(self, cache):
        """Nothing is lost: they are recomputed from the stored fields."""
        cache.set("recompute", cacheable_dump(self._answer()))

        restored = Answer.model_validate(cache.get("recompute"))

        assert restored.citation_count == 1
        assert restored.retrieved[0].found_by == "both"
        assert restored.retrieved[0].chunk.citation == (
            "Synthetic AML CFT Guidelines — §4.1 — p.17"
        )

    def test_an_entry_that_no_longer_validates_is_dropped_not_raised(self, cache):
        """What a build upgrade looks like from the cache's point of view."""
        cache.set("stale", {"answer": "BDT 10,00,000", "gone_field": True})

        assert cache.get_model("stale", Answer) is None
        # Deleted, so the next request is a clean miss rather than a
        # repeated warning on every single hit.
        assert cache.get("stale") is None

    def test_a_valid_entry_comes_back_as_a_model(self, cache):
        cache.set("valid", cacheable_dump(self._answer()))

        restored = cache.get_model("valid", Answer)

        assert restored is not None
        assert restored.citation_count == 1
