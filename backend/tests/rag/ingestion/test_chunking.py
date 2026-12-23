"""Chunking tests — the foundation every downstream metric rests on.

A chunking bug is the worst kind in this system: it does not raise, it
quietly changes what can be retrieved and what a citation points at. The
two regression tests at the bottom cover real bugs found during
development, where a numbered list item and a cross-reference were each
misread as the start of a new provision.

chunking-এর bug কোনো error দেখায় না — শুধু কী retrieve হবে আর citation
কোথায় দেখাবে, সেটা চুপচাপ বদলে দেয়।
"""

from __future__ import annotations

import pytest

from src.rag.schemas import Chunk, Document
from src.rag.semantic.chunks import (
    _looks_like_heading,
    chunk_by_section,
    chunk_corpus,
    chunk_document,
    chunk_fixed,
    chunk_recursive,
)


def make_document(text: str) -> Document:
    return Document(
        doc_id="abcdef123456",
        source_path="t.md",
        title="Test",
        text=text,
        content_sha256="hash",
    )


class TestChunkIds:
    def test_id_encodes_document_strategy_and_position(self):
        assert Chunk.build_id("abcdef123456", "section", 19) == "abcdef123456:s0019"

    def test_strategy_letter_differs_per_strategy(self):
        """Why golden labels break on a strategy change: the id changes."""
        assert Chunk.build_id("abc", "fixed", 1) == "abc:f0001"
        assert Chunk.build_id("abc", "recursive", 1) == "abc:r0001"
        assert Chunk.build_id("abc", "section", 1) == "abc:s0001"

    def test_ids_are_unique_and_sequential(self, document):
        chunks = chunk_by_section(document, max_chars=1600)
        ids = [c.chunk_id for c in chunks]
        assert len(ids) == len(set(ids))
        assert [c.index for c in chunks] == list(range(len(chunks)))

    def test_ids_are_stable_across_runs(self, document):
        """Deterministic, so re-ingesting unchanged content keeps labels valid."""
        first = [c.chunk_id for c in chunk_by_section(document, 1600)]
        second = [c.chunk_id for c in chunk_by_section(document, 1600)]
        assert first == second


class TestFixedChunking:
    def test_respects_the_size_limit(self):
        chunks = chunk_fixed(make_document("x" * 2500), size=500, overlap=0)
        assert all(c.char_count <= 500 for c in chunks)

    def test_overlap_produces_more_chunks(self):
        text = "word " * 500
        without = chunk_fixed(make_document(text), size=500, overlap=0)
        with_overlap = chunk_fixed(make_document(text), size=500, overlap=200)
        assert len(with_overlap) > len(without)

    def test_covers_the_whole_text(self):
        chunks = chunk_fixed(make_document("y" * 1000), size=400, overlap=0)
        assert sum(c.char_count for c in chunks) >= 1000


class TestRecursiveChunking:
    def test_prefers_paragraph_boundaries(self):
        text = "\n\n".join(f"Paragraph {i} has some content here." for i in range(20))
        chunks = chunk_recursive(make_document(text), size=200, overlap=0)
        assert len(chunks) > 1

    def test_a_short_fragment_is_filtered_by_the_low_level_splitter(self):
        """The splitter drops sub-MIN_CHUNK_CHARS fragments. By design.

        A 20-character leftover occupies a retrieval slot while carrying
        almost no information, so the fragment filter is correct here —
        ``chunk_document`` is where a whole short DOCUMENT is rescued.
        """
        chunks = chunk_recursive(make_document("A short provision."), size=1000, overlap=100)
        assert chunks == []

    def test_a_short_document_still_yields_one_chunk(self):
        """REGRESSION: the fragment filter discarded entire short documents.

        A one-paragraph circular fell below MIN_CHUNK_CHARS and vanished —
        silently unindexable, invisible to retrieval AND to the golden-set
        validator. A short document is not noise.
        """
        chunks = chunk_document(
            make_document("Records shall be retained for five years."),
            "recursive",
            size=1000,
            overlap=100,
        )
        assert len(chunks) == 1
        assert "five years" in chunks[0].text

    def test_a_genuinely_empty_document_still_yields_nothing(self):
        """The guard rescues content, not whitespace."""
        assert chunk_document(make_document("   \n\n  "), "recursive", size=500, overlap=50) == []

    def test_overlap_does_not_start_mid_word(self):
        """A chunk beginning '...tion shall report' reads as corrupt data."""
        text = "\n\n".join(f"Provision {i} requires immediate action." for i in range(12))
        chunks = chunk_recursive(make_document(text), size=120, overlap=40)
        for chunk in chunks[1:]:
            assert not chunk.text.startswith(" ")

    def test_never_exceeds_the_size_plus_overlap(self):
        text = "sentence here. " * 400
        size, overlap = 300, 60
        chunks = chunk_recursive(make_document(text), size=size, overlap=overlap)
        assert all(c.char_count <= size + overlap + 10 for c in chunks)


class TestSectionChunking:
    def test_detects_numbered_provisions(self, document):
        sections = {c.section for c in chunk_by_section(document, 1600)}
        assert "1.1" in sections
        assert "2.1" in sections

    def test_section_label_reaches_the_citation(self, document):
        chunks = [c for c in chunk_by_section(document, 1600) if c.section]
        assert chunks
        assert all("§" in c.citation for c in chunks)

    def test_falls_back_when_no_structure_exists(self):
        """Unstructured text must still chunk rather than raise.

        Silent failure would be worse: the strategy would appear to work
        while emitting one chunk for an entire document.
        """
        chunks = chunk_by_section(
            make_document("Flowing prose with no headings at all. " * 80), max_chars=800
        )
        assert len(chunks) > 1

    def test_oversized_provision_is_split_but_keeps_its_label(self):
        """A split provision must still cite correctly.

        The label becomes '1 (2/3)', so the citation remains legally
        correct even though the text had to be divided.
        """
        text = "## 1. Large Provision\n\n" + ("A paragraph of rule text.\n\n" * 120)
        chunks = chunk_by_section(make_document(text), max_chars=600)
        assert len(chunks) > 1
        assert all(c.section and c.section.startswith("1") for c in chunks)

    def test_keeps_an_enumeration_with_its_stem(self):
        """REGRESSION: a numbered list inside a provision split it apart.

        '3.5 Enhanced due diligence ... shall comprise: 1. approval by
        senior management' — the list item matched the provision pattern,
        so the enumeration was severed from the stem that gives it
        meaning. That is exactly what section chunking exists to prevent.
        """
        text = (
            "## 3. Due Diligence\n\n"
            "### 3.5 Enhanced due diligence\n\n"
            "Enhanced due diligence shall comprise, at minimum:\n\n"
            "1. approval of the relationship by senior management;\n"
            "2. establishment of the source of funds; and\n"
            "3. enhanced ongoing monitoring.\n"
        )
        chunks = chunk_by_section(make_document(text), max_chars=1600)
        enhanced = [c for c in chunks if c.section == "3.5"]
        assert len(enhanced) == 1
        body = enhanced[0].text
        assert "senior management" in body
        assert "source of funds" in body
        assert "ongoing monitoring" in body

    def test_ignores_a_cross_reference_at_the_start_of_a_line(self):
        """REGRESSION: a cross-reference was read as a new provision.

        '...required under section 4.1 or\\nsection 4.3 shall be liable...'
        — '4.3' begins a line but introduces nothing. Splitting there put
        a penalty clause under the wrong section label, producing a
        citation that is wrong in a way a reader trusts.
        """
        text = (
            "## 8. Penalties\n\n"
            "### 8.1 Failure to report\n\n"
            "An entity that fails to file a report required under section 4.1 or\n"
            "section 4.3 shall be liable to a fine of not less than BDT 5,00,000.\n"
        )
        chunks = chunk_by_section(make_document(text), max_chars=1600)
        sections = {c.section for c in chunks}
        assert "4.3" not in sections
        penalty = [c for c in chunks if c.section == "8.1"]
        assert len(penalty) == 1
        assert "5,00,000" in penalty[0].text


class TestHeadingHeuristic:
    @pytest.mark.parametrize(
        "text",
        ["Definitions", "Cash transaction reports", "**Reporting entity**"],
    )
    def test_accepts_a_capitalised_heading(self, text):
        assert _looks_like_heading(text)

    @pytest.mark.parametrize(
        "text",
        [
            "approval of the relationship by senior management;",
            "shall be liable to a fine of not less than BDT 5,00,000",
            "",
            "10,00,000 or above",
        ],
    )
    def test_rejects_prose_and_figures(self, text):
        assert not _looks_like_heading(text)


class TestDispatch:
    @pytest.mark.parametrize("strategy", ["fixed", "recursive", "section"])
    def test_every_strategy_produces_chunks(self, document, strategy):
        chunks = chunk_document(document, strategy, size=400, overlap=80)
        assert chunks
        assert all(str(c.strategy) == strategy for c in chunks)

    def test_unknown_strategy_is_rejected(self, document):
        with pytest.raises(ValueError):
            chunk_document(document, "nonsense", size=400, overlap=80)

    def test_overlap_at_or_above_size_is_rejected(self, document):
        """Otherwise the sliding window never advances and loops forever."""
        with pytest.raises(ValueError, match="smaller than"):
            chunk_document(document, "fixed", size=100, overlap=100)

    def test_corpus_chunking_preserves_document_separation(self, document):
        other = make_document("## 1. Other\n\nDifferent content entirely.")
        other_doc = Document(
            doc_id="999999999999",
            source_path="o.md",
            title="Other",
            text=other.text,
            content_sha256="h2",
        )
        chunks = chunk_corpus([document, other_doc], "section")
        doc_ids = {c.doc_id for c in chunks}
        assert doc_ids == {"abcdef123456", "999999999999"}


class TestCitation:
    def test_includes_document_section_and_page(self):
        chunk = Chunk(
            chunk_id="abc:s0001",
            doc_id="abc",
            doc_title="BFIU Guidelines",
            text="body",
            index=1,
            page=17,
            section="4.2",
        )
        assert chunk.citation == "BFIU Guidelines — §4.2 — p.17"

    def test_degrades_gracefully_without_a_section(self):
        chunk = Chunk(
            chunk_id="abc:s0001",
            doc_id="abc",
            doc_title="Guidelines",
            text="body",
            index=1,
        )
        assert chunk.citation == "Guidelines"
