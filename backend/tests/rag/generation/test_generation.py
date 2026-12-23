"""Generation: citations, abstention, and the hallucinated-figure guard.

The three properties asserted here are the ones that make an answer usable
in a compliance setting:

1. a citation resolves to a passage the model was actually shown;
2. a fabricated marker never reaches the user;
3. a monetary figure absent from the context is flagged.

Property 3 is the most consequential. A hallucinated threshold is the most
damaging error this system can make, because it is precisely the part a
reader acts on.

তিন নম্বরটা সবচেয়ে গুরুত্বপূর্ণ: উত্তরে বানানো threshold থাকলে পাঠক ঠিক
সেটার উপরেই কাজ করবেন।
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from src.guardrails.validators.monetary_figures import unsupported_amounts
from src.llm.model_loader import build_generator
from src.rag.constants import AbstainReason
from src.rag.generation.citations import parse_citations
from src.rag.generation.context_builder import build_context
from src.rag.generation.service import AnswerGenerator
from src.rag.schemas import Chunk, Retrieved


def passage(chunk_id: str, text: str, score: float = 0.8) -> Retrieved:
    return Retrieved(
        chunk=Chunk(
            chunk_id=chunk_id,
            doc_id="d1",
            doc_title="AML Guidelines",
            text=text,
            index=0,
            section="4.1",
            content_sha256="h",
        ),
        score=score,
        rerank_score=score,
        final_rank=1,
    )


@pytest.fixture
def generator(settings):
    return AnswerGenerator(build_generator(settings), settings)


#: A budget far larger than any fixture, for the tests that are not about
#: truncation at all.
AMPLE_BUDGET = 100_000


class TestContextAssembly:
    def test_numbers_each_passage(self):
        block, included = build_context(
            [passage("c1", "First provision."), passage("c2", "Second provision.")],
            AMPLE_BUDGET,
        )
        assert "[C1]" in block
        assert "[C2]" in block
        assert len(included) == 2

    def test_header_carries_the_citation_details(self):
        block, _ = build_context([passage("c1", "Body text.")], AMPLE_BUDGET)
        assert "AML Guidelines" in block
        assert "Section 4.1" in block

    def test_truncation_reports_what_actually_fitted(self):
        """Markers index against the passages the model was SHOWN.

        If truncation dropped passage four, [C4] must not resolve to
        something the model never saw.

        The budget is passed directly rather than patched onto a settings
        object, which is the whole reason this stage is a function: the
        test states the condition it is testing instead of arranging a
        configuration that happens to produce it.
        """
        passages = [passage(f"c{i}", "x" * 200) for i in range(5)]
        block, included = build_context(passages, budget=300)
        assert len(included) < len(passages)
        assert f"[C{len(included) + 1}]" not in block


class TestCitationParsing:
    def test_resolves_a_marker_to_its_passage(self, generator):
        supplied = [passage("c1", "First."), passage("c2", "Second.")]
        citations = parse_citations("The rule applies [C2].", supplied)
        assert len(citations) == 1
        assert citations[0].chunk_id == "c2"
        assert citations[0].marker == "[C2]"

    def test_resolves_several_markers(self, generator):
        supplied = [passage("c1", "First."), passage("c2", "Second.")]
        citations = parse_citations("Both apply [C1][C2].", supplied)
        assert {c.chunk_id for c in citations} == {"c1", "c2"}

    def test_deduplicates_a_repeated_marker(self, generator):
        supplied = [passage("c1", "First.")]
        citations = parse_citations("A [C1] and B [C1].", supplied)
        assert len(citations) == 1

    def test_drops_a_fabricated_marker(self, generator):
        """A model inventing [C9] when two passages were supplied.

        A fabricated citation is worse than none, because it looks
        verifiable. It must never reach a user.
        """
        supplied = [passage("c1", "First."), passage("c2", "Second.")]
        citations = parse_citations("As stated [C9].", supplied)
        assert citations == []

    def test_ignores_a_zero_marker(self, generator):
        supplied = [passage("c1", "First.")]
        assert parse_citations("See [C0].", supplied) == []

    def test_includes_a_verifiable_quote(self, generator):
        supplied = [passage("c1", "Records shall be retained for five years.")]
        citations = parse_citations("Five years [C1].", supplied)
        assert "five years" in citations[0].quote


class TestAmountGuardrail:
    def test_passes_when_the_figure_is_in_the_context(self, generator):
        supplied = [passage("c1", "Report any cash transaction of BDT 10,00,000 or above.")]
        unsupported = unsupported_amounts("The threshold is BDT 10,00,000.", supplied)
        assert unsupported == []

    def test_flags_a_figure_absent_from_the_context(self, generator):
        supplied = [passage("c1", "Report any cash transaction of BDT 10,00,000 or above.")]
        unsupported = unsupported_amounts("The threshold is BDT 25,00,000.", supplied)
        assert Decimal("2500000.00") in unsupported

    def test_is_not_defeated_by_formatting(self, generator):
        """ "10 lakh", "10,00,000" and "1000000" are the same amount.

        Comparison happens on normalised Decimals, so a formatting
        difference cannot smuggle a figure past the guard — nor trigger a
        false alarm.
        """
        supplied = [passage("c1", "a threshold of BDT 10,00,000 applies")]
        assert unsupported_amounts("the limit is 10 lakh", supplied) == []
        assert unsupported_amounts("the limit is 1000000", supplied) == []

    def test_ignores_section_numbers(self, generator):
        """ "Section 4.2" must not be read as a monetary amount."""
        supplied = [passage("c1", "See Section 4.2 and Section 7.1.")]
        assert unsupported_amounts("Per Section 4.2 and 7.1.", supplied) == []

    def test_no_amounts_anywhere_is_clean(self, generator):
        supplied = [passage("c1", "A report shall be filed promptly.")]
        assert unsupported_amounts("File it promptly [C1].", supplied) == []


class TestAbstention:
    def test_abstains_when_nothing_was_retrieved(self, generator):
        answer = generator.generate("What is the threshold?", [])
        assert answer.abstained
        assert answer.abstain_reason is AbstainReason.NO_PASSAGES
        assert answer.citations == []

    def test_abstains_below_the_relevance_floor(self, generator, settings):
        """The floor applies to normalised rerank scores."""
        low = passage("c1", "Unrelated content.", score=0.05)
        answer = generator.generate("What is the threshold?", [low])
        assert answer.abstained
        assert answer.abstain_reason is AbstainReason.BELOW_SCORE_FLOOR
        assert str(settings.min_context_score) in (answer.abstain_detail or "")

    def test_does_not_apply_the_floor_to_unreranked_scores(self, generator):
        """RRF values live around 0.03 — comparing them to a 0.25 floor
        would abstain on every single question.

        RRF score-এর scale সম্পূর্ণ আলাদা (≈0.03); ওটার সাথে 0.25 তুলনা
        করলে প্রতিটা প্রশ্নেই abstain হবে।
        """
        unreranked = Retrieved(
            chunk=Chunk(
                chunk_id="c1",
                doc_id="d1",
                doc_title="Doc",
                text="Report cash transactions of BDT 10,00,000 or above.",
                index=0,
                content_sha256="h",
            ),
            score=0.032,
            rrf_score=0.032,
            rerank_score=None,
            final_rank=1,
        )
        answer = generator.generate("What is the threshold?", [unreranked])
        assert answer.abstain_reason is not AbstainReason.BELOW_SCORE_FLOOR

    def test_a_correct_abstention_is_not_an_error(self, generator):
        """Abstention is a value, not an exception.

        The answer object carries a typed reason, so the harness can
        measure how often the system declines when it should.
        """
        answer = generator.generate("Anything?", [])
        assert answer.abstained is True
        assert answer.abstain_reason is not None
        assert answer.generator


class TestGenerationWithTheEchoProvider:
    def test_produces_a_cited_answer(self, generator):
        supplied = [
            passage(
                "c1", "A reporting entity shall report cash transactions of BDT 10,00,000 or above."
            ),
            passage("c2", "The report is due within 21 days of month end."),
        ]
        answer = generator.generate("What is the threshold?", supplied)
        assert not answer.abstained
        assert answer.citations
        assert all(c.chunk_id in {"c1", "c2"} for c in answer.citations)

    def test_records_the_configuration_fingerprint(self, generator):
        supplied = [passage("c1", "Report cash transactions of BDT 10,00,000 or above.")]
        answer = generator.generate("Threshold?", supplied)
        assert answer.config_fingerprint
        assert len(answer.config_fingerprint) == 16

    def test_fingerprint_changes_with_the_configuration(self, generator, settings):
        first = generator.fingerprint()
        generator.settings = settings.model_copy(update={"final_top_k": 9})
        assert generator.fingerprint() != first
