"""Golden-set validation and the pipeline end to end.

``TestGoldenValidation`` covers the single most common evaluation bug in
RAG work: a chunking-strategy change invalidates every chunk id, labels
stop resolving, recall silently collapses, and the natural conclusion is
that the retriever regressed. It did not — the labels did. The validator
exists to say so, and these tests prove it does.

সবচেয়ে সাধারণ ভুল: chunking strategy বদলালে সব chunk_id বদলায়, তাই label
আর মেলে না, recall শূন্যের দিকে নামে — আর মনে হয় retriever নষ্ট হয়েছে।
validator সেটাই ধরিয়ে দেয়।
"""

from __future__ import annotations

import json

import pytest

from src.exceptions import EmptyIndexError, GoldenDatasetError
from src.harness.golden import (
    filter_questions,
    load_golden,
    save_golden,
    summarise,
    validate_golden,
)
from src.harness.runner import Evaluator
from src.harness.schemas import GoldenQuestion
from src.providers.vector_store import make_store
from src.rag.semantic.chunks import chunk_corpus
from src.rag.service import RAGPipeline


def question(qid: str, chunk_ids: list[str], answerable: bool = True) -> GoldenQuestion:
    return GoldenQuestion(
        qid=qid,
        question=f"Question {qid}?",
        relevant_chunk_ids=chunk_ids,
        relevant_doc_ids=sorted({c.split(":")[0] for c in chunk_ids}),
        expected_answer_points=["figure"],
        is_answerable=answerable,
        category="threshold",
    )


class TestGoldenValidation:
    def test_labels_that_resolve_are_valid(self, chunks):
        known = {c.chunk_id for c in chunks}
        first = next(iter(known))
        report = validate_golden([question("Q001", [first])], known)
        assert report.is_valid
        assert report.missing_chunk_refs == 0

    def test_an_unresolvable_label_is_reported(self, chunks):
        known = {c.chunk_id for c in chunks}
        report = validate_golden([question("Q001", ["nonexistent:s9999"])], known)
        assert not report.is_valid
        assert report.missing_chunk_refs == 1
        assert report.issues[0].qid == "Q001"

    def test_a_strategy_change_is_caught_and_explained(self, document):
        """THE bug this validator exists for.

        Labels written against `section` chunk ids cannot resolve against a
        `fixed` index, because the ids encode the strategy. Without this
        check, recall silently drops to zero and looks like a retrieval
        regression.
        """
        section_chunks = chunk_corpus([document], "section")
        fixed_chunks = chunk_corpus([document], "fixed")

        labels = [question("Q001", [section_chunks[1].chunk_id])]

        assert validate_golden(labels, {c.chunk_id for c in section_chunks}).is_valid
        report = validate_golden(labels, {c.chunk_id for c in fixed_chunks})
        assert not report.is_valid
        # The warning must name the cause, not merely the symptom.
        assert any("chunking-strategy change" in w for w in report.warnings)

    def test_an_answerable_question_without_labels_is_flagged(self, chunks):
        """It contributes a guaranteed zero to recall, which is
        indistinguishable from a retrieval failure."""
        known = {c.chunk_id for c in chunks}
        report = validate_golden([question("Q001", [])], known)
        assert not report.is_valid
        assert "answerable but has no" in report.issues[0].problem

    def test_an_unanswerable_question_with_labels_is_flagged(self, chunks):
        known = {c.chunk_id for c in chunks}
        first = next(iter(known))
        report = validate_golden([question("Q001", [first], answerable=False)], known)
        assert not report.is_valid
        assert "unanswerable" in report.issues[0].problem

    def test_warns_when_too_few_abstention_tests(self, chunks):
        """Without them the abstention rate is unmeasured, and a system
        that always answers scores the same as one that knows when to stop."""
        known = {c.chunk_id for c in chunks}
        first = next(iter(known))
        labels = [question(f"Q{i:03d}", [first]) for i in range(25)]
        report = validate_golden(labels, known)
        assert any("unanswerable" in w for w in report.warnings)

    def test_warns_when_the_set_is_too_small(self, chunks):
        known = {c.chunk_id for c in chunks}
        first = next(iter(known))
        report = validate_golden([question("Q001", [first])], known)
        assert any("Only 1 questions" in w for w in report.warnings)

    def test_falls_back_to_document_level_when_chunk_labels_are_absent(self, chunks):
        known = {c.chunk_id for c in chunks}
        doc_only = GoldenQuestion(
            qid="Q001",
            question="Q?",
            relevant_chunk_ids=[],
            relevant_doc_ids=["abcdef123456"],
            is_answerable=True,
        )
        report = validate_golden([doc_only], known)
        assert report.is_valid


class TestGoldenIO:
    def test_round_trips_through_jsonl(self, tmp_path, chunks):
        path = tmp_path / "golden.jsonl"
        first = chunks[0].chunk_id
        original = [question("Q002", [first]), question("Q001", [first])]
        save_golden(original, path)

        loaded = load_golden(path)
        assert len(loaded) == 2
        # Sorted on write, so a one-label edit produces a readable diff
        # rather than rewriting the whole file.
        assert [q.qid for q in loaded] == ["Q001", "Q002"]

    def test_skips_comments_and_blank_lines(self, tmp_path):
        path = tmp_path / "golden.jsonl"
        payload = {
            "qid": "Q001",
            "question": "Threshold?",
            "relevant_chunk_ids": ["abcdef123456:s0001"],
            "relevant_doc_ids": ["abcdef123456"],
            "expected_answer_points": [],
            "is_answerable": True,
            "category": "threshold",
            "difficulty": "easy",
            "notes": "",
        }
        path.write_text(
            "# a maintainer's note about why this label is odd\n\n" + json.dumps(payload) + "\n",
            encoding="utf-8",
        )
        assert len(load_golden(path)) == 1

    def test_a_malformed_line_is_skipped_not_fatal(self, tmp_path):
        """One bad edit must not make the whole dataset unloadable."""
        path = tmp_path / "golden.jsonl"
        good = {
            "qid": "Q001",
            "question": "Threshold?",
            "relevant_chunk_ids": ["abcdef123456:s0001"],
            "is_answerable": True,
        }
        path.write_text(json.dumps(good) + "\n{ not valid json\n", encoding="utf-8")
        assert len(load_golden(path)) == 1

    def test_a_duplicate_qid_is_rejected(self, tmp_path):
        """A duplicate would be scored twice and weight that question
        double in every mean."""
        path = tmp_path / "golden.jsonl"
        payload = {
            "qid": "Q001",
            "question": "Threshold?",
            "relevant_chunk_ids": ["abcdef123456:s0001"],
            "is_answerable": True,
        }
        path.write_text(json.dumps(payload) + "\n" + json.dumps(payload) + "\n", encoding="utf-8")
        assert len(load_golden(path)) == 1

    def test_a_missing_file_names_the_fix(self, tmp_path):
        with pytest.raises(GoldenDatasetError, match="not found"):
            load_golden(tmp_path / "absent.jsonl")

    def test_a_file_with_nothing_valid_is_an_error(self, tmp_path):
        """Evaluating against nothing would report a meaningless 0.0."""
        path = tmp_path / "golden.jsonl"
        path.write_text("# only a comment\n", encoding="utf-8")
        with pytest.raises(GoldenDatasetError):
            load_golden(path)


class TestFiltering:
    def test_limit_truncates_deterministically(self, chunks):
        """In qid order, not randomly: two runs with the same limit must
        score the same questions or they are not comparable."""
        first = chunks[0].chunk_id
        labels = [question(f"Q{i:03d}", [first]) for i in range(10)]
        selected = filter_questions(labels, limit=3)
        assert [q.qid for q in selected] == ["Q000", "Q001", "Q002"]

    def test_filters_by_category(self, chunks):
        first = chunks[0].chunk_id
        labels = [question("Q001", [first]), question("Q002", [first])]
        labels[1] = labels[1].model_copy(update={"category": "penalty"})
        assert len(filter_questions(labels, category="penalty")) == 1

    def test_summary_counts_composition(self, chunks):
        first = chunks[0].chunk_id
        labels = [
            question("Q001", [first]),
            question("Q002", [], answerable=False),
        ]
        summary = summarise(labels)
        assert summary["total"] == 2
        assert summary["answerable"] == 1
        assert summary["unanswerable"] == 1


class TestPipelineEndToEnd:
    def test_ingests_and_retrieves(self, document, embedder, settings):
        pipeline = RAGPipeline(
            make_store("memory"),
            embedder=embedder,
            use_rerank=False,
            enable_generation=False,
            settings=settings,
        )
        stats = pipeline.ingest_chunks(chunk_corpus([document], "section"))
        assert stats.chunks_created > 0
        assert pipeline.chunk_count == stats.chunks_created

        results = pipeline.retrieve("cash transaction reporting threshold")
        assert results
        assert all(r.final_rank > 0 for r in results)

    def test_querying_an_empty_index_names_the_fix(self, embedder, settings):
        pipeline = RAGPipeline(
            make_store("memory"),
            embedder=embedder,
            enable_generation=False,
            settings=settings,
        )
        with pytest.raises(EmptyIndexError, match="Ingest a corpus first"):
            pipeline.retrieve("anything")

    def test_ingestion_is_idempotent(self, document, embedder, settings):
        """Re-ingesting unchanged content must not double the index.

        A duplicated chunk would also be counted twice by precision,
        quietly flattering the metrics.
        """
        pipeline = RAGPipeline(
            make_store("memory"),
            embedder=embedder,
            enable_generation=False,
            settings=settings,
        )
        chunks = chunk_corpus([document], "section")
        pipeline.ingest_chunks(chunks)
        first_count = pipeline.chunk_count
        pipeline.ingest_chunks(chunks)
        assert pipeline.chunk_count == first_count

    def test_the_config_fingerprint_changes_with_the_configuration(
        self, document, embedder, settings
    ):
        def build(**overrides):
            return RAGPipeline(
                make_store("memory"),
                embedder=embedder,
                enable_generation=False,
                settings=settings,
                **overrides,
            )

        assert (
            build(use_hybrid=True).config_fingerprint()
            != build(use_hybrid=False).config_fingerprint()
        )

    def test_retrieval_only_evaluation_costs_nothing(self, document, embedder, settings):
        """The claim that makes this harness usable: free measurement."""
        pipeline = RAGPipeline(
            make_store("memory"),
            embedder=embedder,
            use_rerank=False,
            enable_generation=False,
            settings=settings,
        )
        chunks = chunk_corpus([document], "section")
        pipeline.ingest_chunks(chunks)

        labels = [question("Q001", [chunks[2].chunk_id])]
        result, per_question = Evaluator(settings=settings).evaluate_retrieval(
            pipeline, labels, "test"
        )

        assert result.cost.llm_calls == 0
        assert result.cost.estimated_usd == 0.0
        assert result.cost.is_zero_cost
        assert len(per_question) == 1
        assert per_question[0].diagnosis

    def test_document_level_scoring_projects_both_sides(self, document, embedder, settings):
        """REGRESSION: expanding only the relevant set capped recall@k.

        Projecting just the labels to every chunk of a document makes
        |relevant| huge, so recall@5 cannot exceed 5/|chunks| and a
        perfect retriever scores ~0.2. Both sides must be projected.
        """
        pipeline = RAGPipeline(
            make_store("memory"),
            embedder=embedder,
            use_rerank=False,
            enable_generation=False,
            settings=settings,
        )
        chunks = chunk_corpus([document], "section")
        pipeline.ingest_chunks(chunks)

        labels = [question("Q001", [chunks[2].chunk_id])]
        result, _ = Evaluator(settings=settings).evaluate_retrieval(
            pipeline, labels, "doc-level", document_level=True
        )
        # One document, and it is certain to be retrieved — so document
        # level recall must be 1.0, not a fraction of the chunk count.
        assert result.retrieval.recall_at_5 == 1.0
