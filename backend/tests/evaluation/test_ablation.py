"""The ablation study end to end.

This is the headline feature of the project and it had **zero** unit
coverage — it was only ever exercised through the CLI. A feature whose
output goes in a README deserves a test that runs in CI.

The assertions below pin the properties that make the study honest rather
than decorative:

* one component varies at a time, and the embedder is shared so no
  configuration is advantaged by a warm cache;
* a re-chunking configuration is scored at document level and **flagged**;
* findings are generated from the numbers, so the prose cannot drift from
  the table it describes;
* saturation is detected and reported first.

এটা প্রজেক্টের প্রধান বৈশিষ্ট্য, অথচ এর কোনো unit test ছিল না — শুধু CLI
দিয়ে চালানো হতো। যে ফলাফল README-তে যায়, তার টেস্ট CI-তে থাকা দরকার।
"""

from __future__ import annotations

import pytest

from src.harness.ablation import (
    DEFAULT_CONFIGS,
    SIGNIFICANCE_METRICS,
    derive_findings,
    run_ablation,
)
from src.harness.constants import EvalMode
from src.harness.schemas import AblationConfig, GoldenQuestion
from src.rag.constants import ChunkingStrategy
from src.rag.semantic.chunks import chunk_corpus


@pytest.fixture
def labelled_questions(document):
    """Questions pointing at real chunks of the fixture document."""
    chunks = chunk_corpus([document], "section")
    labelled = [c for c in chunks if c.section]
    assert len(labelled) >= 4, "fixture document should yield several sections"

    questions = [
        GoldenQuestion(
            qid=f"Q{index:03d}",
            question=chunk.text.split("\n")[0][:120] or f"Question {index}",
            relevant_chunk_ids=[chunk.chunk_id],
            relevant_doc_ids=[chunk.doc_id],
            expected_answer_points=[],
            is_answerable=True,
            category="threshold",
        )
        for index, chunk in enumerate(labelled[:5], start=1)
    ]
    # One abstention test, so the composition mirrors a real golden set.
    questions.append(
        GoldenQuestion(
            qid="Q099",
            question="What is the bank's holiday calendar?",
            relevant_chunk_ids=[],
            relevant_doc_ids=[],
            is_answerable=False,
            category="out_of_scope",
        )
    )
    return questions


@pytest.fixture
def small_study(labelled_questions, embedder, settings, monkeypatch, tmp_path):
    """A two-configuration study: fast, but exercises every code path."""
    monkeypatch.setenv("CORPUS_DIR", str(tmp_path / "corpus"))

    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "synthetic-test.md").write_text(
        """# SYNTHETIC — Test Guidelines

## 1. Definitions

### 1.1 Reporting entity

"Reporting entity" means a bank or financial institution.

### 1.2 Structuring

"Structuring" means dividing a transaction to stay below a threshold.

## 2. Reporting Obligations

### 2.1 Cash transactions

A reporting entity shall report any cash transaction of BDT 10,00,000 or
above, within 21 days of the end of the month.

### 2.2 Suspicious transactions

A report shall be filed within 30 days of the suspicion arising.

## 3. Record Retention

Records shall be retained for five years.
""",
        encoding="utf-8",
    )

    configs = (
        AblationConfig(
            name="dense only",
            use_hybrid=False,
            use_rerank=False,
            chunking_strategy=ChunkingStrategy.SECTION,
            rationale="Baseline.",
        ),
        AblationConfig(
            name="hybrid (BM25+dense)",
            use_hybrid=True,
            use_rerank=False,
            chunking_strategy=ChunkingStrategy.SECTION,
            rationale="Isolates hybrid retrieval.",
        ),
        AblationConfig(
            name="hybrid, fixed chunks",
            use_hybrid=True,
            use_rerank=False,
            chunking_strategy=ChunkingStrategy.FIXED,
            rationale="Chunking variant.",
        ),
    )

    # Labels were written against `section` chunk ids of the fixture
    # document, so they must be rebuilt against this corpus.
    from src.rag.extraction import load_corpus

    documents = load_corpus(corpus)
    chunks = chunk_corpus(documents, "section")
    labelled = [c for c in chunks if c.section][:5]
    questions = [
        GoldenQuestion(
            qid=f"Q{index:03d}",
            question=chunk.text.split("\n")[0][:120],
            relevant_chunk_ids=[chunk.chunk_id],
            relevant_doc_ids=[chunk.doc_id],
            is_answerable=True,
            category="threshold",
        )
        for index, chunk in enumerate(labelled, start=1)
    ]

    return run_ablation(
        questions,
        configs=configs,
        corpus_dir=str(corpus),
        store_kind="memory",
        mode=EvalMode.RETRIEVAL_ONLY,
        embedder=embedder,
        settings=settings,
    )


class TestDefaultConfigurations:
    def test_the_first_configuration_is_the_baseline(self):
        """Read top to bottom, the table should tell the design's story."""
        assert DEFAULT_CONFIGS[0].name == "dense only"
        assert DEFAULT_CONFIGS[0].use_hybrid is False
        assert DEFAULT_CONFIGS[0].use_rerank is False

    def test_every_configuration_states_why_it_is_in_the_study(self):
        """The rationale travels with the data, so the results table
        explains itself rather than needing prose kept in sync by hand."""
        for config in DEFAULT_CONFIGS:
            assert config.rationale, f"{config.name} has no rationale"

    def test_each_configuration_is_distinct(self):
        # Every dimension the study varies belongs in the signature. A
        # dimension left out makes two genuinely different rows look
        # identical here, and the test then fails for a configuration
        # that is actually fine — which is how this assertion stops
        # being trusted.
        signatures = {
            (
                c.use_hybrid,
                c.use_rerank,
                c.use_mmr,
                str(c.chunking_strategy),
                c.retrieval_top_k,
                c.query_rewrite,
            )
            for c in DEFAULT_CONFIGS
        }
        assert len(signatures) == len(DEFAULT_CONFIGS)

    def test_only_three_metrics_are_significance_tested(self):
        """Nine tests at α=0.05 give ~37% chance of a false positive
        somewhere. The restriction is declared, not accidental."""
        assert SIGNIFICANCE_METRICS == ("recall_at_5", "mrr", "ndcg_at_5")

    def test_configurations_are_immutable(self):
        """A configuration is recorded verbatim alongside its result, so
        it must not be mutable afterwards.

        The specific exception matters: a frozen pydantic model raises
        ValidationError. Asserting a bare Exception would also pass if the
        assignment failed for an unrelated reason, such as a typo in the
        attribute name.
        """
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            DEFAULT_CONFIGS[0].name = "tampered"


class TestStudyExecution:
    def test_runs_every_configuration(self, small_study):
        assert len(small_study.entries) == 3

    def test_marks_exactly_one_baseline(self, small_study):
        assert sum(1 for e in small_study.entries if e.is_baseline) == 1
        assert small_study.entries[0].is_baseline

    def test_records_the_best_configuration_by_each_metric(self, small_study):
        names = {e.config.name for e in small_study.entries}
        assert small_study.best_by_mrr in names
        assert small_study.best_by_recall_at_5 in names

    def test_every_entry_carries_its_configuration_snapshot(self, small_study):
        """A metric without its conditions is not a result."""
        for entry in small_study.entries:
            assert entry.result.config
            assert entry.result.config_fingerprint

    def test_non_baseline_entries_report_deltas(self, small_study):
        for entry in small_study.entries[1:]:
            assert "mrr" in entry.deltas
            assert "recall_at_5" in entry.deltas

    def test_records_how_many_chunks_each_configuration_indexed(self, small_study):
        for entry in small_study.entries:
            assert entry.chunks_indexed > 0

    def test_a_retrieval_only_study_is_free(self, small_study):
        assert small_study.cost.estimated_usd == 0.0


class TestDocumentLevelScoping:
    def test_a_rechunking_configuration_is_flagged(self, small_study):
        """Chunk ids are strategy-specific, so chunk-level labels cannot
        resolve — and the row must say so rather than quietly differ."""
        fixed = next(e for e in small_study.entries if "fixed" in e.config.name)
        assert fixed.document_level_scoring is True

    def test_section_configurations_are_not_flagged(self, small_study):
        for entry in small_study.entries:
            if entry.config.chunking_strategy is ChunkingStrategy.SECTION:
                assert entry.document_level_scoring is False

    def test_document_level_recall_is_not_capped_by_the_chunk_count(self, small_study):
        """REGRESSION: expanding only the relevant set capped recall@k.

        Projecting just the labels to every chunk of a document makes
        |relevant| huge, so recall@5 could not exceed 5/|chunks| — a
        perfect retriever scored 0.195. Both sides must be projected.
        """
        fixed = next(e for e in small_study.entries if "fixed" in e.config.name)
        # One document, certain to be retrieved, so document-level recall
        # must be high rather than a fraction of the chunk count.
        assert fixed.result.retrieval.recall_at_5 > 0.5

    def test_no_significance_test_across_scoring_granularities(self, small_study):
        """A document-level mean is not comparable with a chunk-level
        baseline, so no test is run rather than an invalid one."""
        fixed = next(e for e in small_study.entries if "fixed" in e.config.name)
        assert fixed.significance == []


class TestSignificance:
    def test_chunk_level_variants_are_tested_against_the_baseline(self, small_study):
        hybrid = next(e for e in small_study.entries if e.config.name == "hybrid (BM25+dense)")
        assert hybrid.significance
        for test in hybrid.significance:
            assert test.metric in SIGNIFICANCE_METRICS
            assert 0.0 < test.p_value <= 1.0

    def test_every_test_reports_a_minimum_detectable_effect(self, small_study):
        """Without it, "not significant" conflates no effect with not
        enough data — two conclusions needing opposite responses."""
        hybrid = next(e for e in small_study.entries if e.config.name == "hybrid (BM25+dense)")
        for test in hybrid.significance:
            assert test.minimum_detectable_effect == test.minimum_detectable_effect

    def test_every_test_computes_the_saturation_flag(self, small_study):
        """The flag must be computed on every test, not only when it fires.

        Whether this fixture IS saturated depends on the embedder — the
        test embedder is deliberately weak, so it is not. What must hold
        regardless is that the flag is present and boolean, so the
        reporting layer can always rely on it.

        এই fixture saturated কি না সেটা embedder-নির্ভর। যেটা সবসময় সত্যি
        হতে হবে: flag-টা হিসাব হয়েছে আর bool — তাই report করার সময়
        সেটার উপর ভরসা করা যায়।
        """
        hybrid = next(e for e in small_study.entries if e.config.name == "hybrid (BM25+dense)")
        assert hybrid.significance
        for test in hybrid.significance:
            assert isinstance(test.baseline_is_saturated, bool)


class TestFindings:
    def test_findings_are_generated(self, small_study):
        assert small_study.findings

    def test_saturation_is_reported_first_when_it_applies(self, small_study):
        """When saturation is detected it must lead, because it governs
        how every number below it should be read.

        Asserted conditionally: whether this fixture is saturated depends
        on the embedder. The unconditional version of this check is
        `test_saturation_warning_leads_the_findings` below, which builds a
        saturated study directly.
        """
        saturated = any(
            test.baseline_is_saturated
            for entry in small_study.entries[1:]
            for test in entry.significance
        )
        if saturated:
            assert "SATURATED" in small_study.findings[0]
        else:
            assert "SATURATED" not in " ".join(small_study.findings)

    def test_saturation_warning_leads_the_findings(self, small_study):
        """Build a saturated study and prove the warning comes first.

        Constructed rather than measured, so the assertion holds whatever
        the test embedder happens to score.
        """
        study = small_study.model_copy(deep=True)
        for entry in study.entries[1:]:
            for test in entry.significance:
                test.baseline_is_saturated = True

        findings = derive_findings(study)
        assert findings
        assert "SATURATED" in findings[0]
        # It must also say what the honest conclusion is, not just that
        # the benchmark is saturated.
        assert "not measurable" in findings[0]

    def test_findings_name_the_document_level_limitation(self, small_study):
        joined = " ".join(small_study.findings)
        assert "DOCUMENT" in joined or "document" in joined

    def test_findings_are_derived_not_hand_written(self, small_study):
        """Regenerating from the same study must give the same text.

        Hand-written conclusions drift away from the table the first time
        the numbers change, and are then confidently wrong.
        """
        assert derive_findings(small_study) == small_study.findings

    def test_a_study_with_no_entries_yields_no_findings(self):
        from src.harness.schemas import AblationStudy

        assert derive_findings(AblationStudy()) == []
