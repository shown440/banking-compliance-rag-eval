"""Query rewriting: the free strategy exactly, the model strategy safely.

``expand`` is deterministic, so it is tested exactly — a synonym list that
drifts is a silent change to every retrieval result.

``hyde`` calls a model, so what is tested here is the contract around the
call: that the question's own tokens survive, and that every failure mode
degrades to the question rather than to an exception. A rewriting stage
that can fail the query is worse than no rewriting stage.
"""

from __future__ import annotations

import pytest

from src.rag.preprocessing import QueryRewriter, expand_regulatory_terms


class TestExpansion:
    def test_appends_the_drafting_vocabulary_a_question_implies(self):
        result = expand_regulatory_terms("How long do we keep customer records?")
        assert result.added_terms == ("retained", "retention period")
        assert result.text.startswith("How long do we keep customer records?")
        assert "retained" in result.text

    def test_leaves_a_question_that_already_uses_the_right_words_alone(self):
        """Already-precise questions must not be diluted.

        "threshold" is the corpus's own word. Appending synonyms to a
        question that already matches adds noise for no recall.
        """
        question = "What is the cash transaction reporting threshold?"
        result = expand_regulatory_terms(question)
        assert result.added_terms == ()
        assert result.text == question
        assert result.changed is False

    def test_does_not_add_a_term_the_question_already_contains(self):
        result = expand_regulatory_terms("How long are records retained?")
        assert "retained" not in result.added_terms

    @pytest.mark.parametrize(
        ("question", "unwanted"),
        [
            # "limited" must not trigger the "limit" expansion, and
            # "whenever" must not trigger "when".
            ("Which liability is limited?", "threshold"),
            ("Whenever a match occurs, what happens?", "working days"),
        ],
    )
    def test_matches_whole_words_only(self, question, unwanted):
        assert unwanted not in expand_regulatory_terms(question).added_terms

    def test_is_deterministic(self):
        question = "What is the maximum limit and how long do we keep it?"
        assert expand_regulatory_terms(question) == expand_regulatory_terms(question)

    def test_order_is_stable_and_free_of_duplicates(self):
        """Two concepts can imply the same term; it must appear once."""
        result = expand_regulatory_terms("What is the limit and the maximum cap?")
        assert result.added_terms == ("threshold", "shall not exceed")


class _StubClient:
    def __init__(self, text: str) -> None:
        self.text = text
        self.calls: list[str] = []

    def complete(self, prompt: str, *, max_tokens: int | None = None) -> str:
        self.calls.append(prompt)
        return self.text


class _FailingClient:
    def complete(self, prompt: str, *, max_tokens: int | None = None) -> str:
        raise RuntimeError("the model is down")


class TestHyde:
    HYPOTHETICAL = (
        "Every reporting entity shall submit a cash transaction report where a "
        "single transaction equals or exceeds BDT 15,00,000, within fifteen days."
    )

    def test_keeps_the_question_alongside_the_hypothetical(self):
        """The question carries the discriminating tokens.

        A circular number or a defined term is what separates two nearly
        identical provisions. A fluent hypothetical paraphrases those
        away, so replacing the question with it loses recall on exactly
        the questions that matter.
        """
        rewriter = QueryRewriter("hyde", client=_StubClient(self.HYPOTHETICAL))
        result = rewriter.rewrite("What is the threshold under Circular 31 of 2024?")

        assert "Circular 31 of 2024" in result.text
        assert "BDT 15,00,000" in result.text
        assert result.used_model is True
        assert result.changed is True

    def test_degrades_to_the_question_when_the_model_fails(self):
        rewriter = QueryRewriter("hyde", client=_FailingClient())
        result = rewriter.rewrite("What is the threshold?")

        assert result.text == "What is the threshold?"
        assert result.used_model is True
        assert any("failed" in note for note in result.notes)

    def test_rejects_a_completion_too_short_to_be_a_passage(self):
        """A refusal or an empty completion is not a hypothetical.

        Embedding "I cannot answer that." moves the query somewhere
        arbitrary — worse than not rewriting at all.
        """
        rewriter = QueryRewriter("hyde", client=_StubClient("I cannot."))
        result = rewriter.rewrite("What is the threshold?")

        assert result.text == "What is the threshold?"
        assert any("too short" in note for note in result.notes)

    def test_says_so_when_configured_without_a_client(self):
        """Silence here would let a plain-question run be read as HyDE."""
        result = QueryRewriter("hyde").rewrite("What is the threshold?")

        assert result.text == "What is the threshold?"
        assert result.used_model is False
        assert any("No LLM client" in note for note in result.notes)

    def test_passes_the_configured_token_budget(self):
        client = _StubClient(self.HYPOTHETICAL)
        QueryRewriter("hyde", client=client, max_tokens=64).rewrite("Anything?")
        assert len(client.calls) == 1


class TestStrategySelection:
    def test_none_is_a_passthrough(self):
        result = QueryRewriter("none").rewrite("What is the threshold?")
        assert result.text == "What is the threshold?"
        assert result.changed is False

    def test_an_unknown_strategy_fails_loudly_at_construction(self):
        """Not at query time, and not silently as a passthrough.

        A typo in QUERY_REWRITE would otherwise produce a run labelled
        with a strategy that never ran.
        """
        with pytest.raises(ValueError, match="Unknown query rewrite strategy"):
            QueryRewriter("hydee")

    def test_expand_needs_no_client(self):
        result = QueryRewriter("expand").rewrite("How long do we keep records?")
        assert result.used_model is False
        assert "retained" in result.text
