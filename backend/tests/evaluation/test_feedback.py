"""The feedback loop's logic, without a database.

What is testable here is everything that decides *whether* a complaint
becomes a label: the schema that refuses a malformed verdict, the
fingerprint that says whether the complaint is still reproducible, and
the mapping that puts that judgement in front of a reviewer. The HTTP
wiring and the two-step review gate need Postgres and are covered in
``tests/integration/test_api.py``.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError as PydanticValidationError

from src.harness.feedback_router import _to_item
from src.harness.models import AnswerFeedback
from src.harness.schemas import FeedbackRequest, PromoteFeedbackRequest
from src.rag.generation.service import answer_fingerprint


def make_row(**overrides) -> AnswerFeedback:
    """An unsaved row. No session: the mapping under test is pure."""
    row = AnswerFeedback(
        question="What is the cash transaction reporting threshold?",
        answer_text="BDT 15,00,000 [1]",
        verdict="wrong",
        comment="Quoted the superseded circular.",
        retrieved_chunk_ids=["abc123:s0001"],
        cited_chunk_ids=["abc123:s0001"],
        abstained=False,
        config_fingerprint="fingerprint-a",
        submitted_by="viewer@example.com",
        status="new",
    )
    for key, value in overrides.items():
        setattr(row, key, value)
    # Set by the database on insert; the mapping needs them present.
    row.id = 1
    row.created_at = datetime(2026, 12, 22, tzinfo=UTC)
    return row


class TestFeedbackRequest:
    def test_rejects_an_unknown_verdict(self):
        """The column has a CHECK constraint; the schema states it too.

        Relying on the constraint alone would turn a typo into a 500 from
        the driver instead of a 422 naming the field.
        """
        with pytest.raises(PydanticValidationError):
            FeedbackRequest(question="Is this right?", verdict="terrible")

    def test_rejects_an_unknown_field_rather_than_ignoring_it(self):
        """``_Request`` forbids extras, so a renamed field fails loudly."""
        with pytest.raises(PydanticValidationError):
            FeedbackRequest(question="Is this right?", verdict="wrong", rating=1)

    def test_a_verdict_is_enough(self):
        """A thumbs-down with no comment is still worth recording."""
        payload = FeedbackRequest(question="Is this right?", verdict="wrong")
        assert payload.comment == ""
        assert payload.retrieved_chunk_ids == []
        assert payload.abstained is False

    @pytest.mark.parametrize("verdict", ["helpful", "wrong", "incomplete"])
    def test_accepts_every_verdict_the_column_allows(self, verdict):
        """Schema and CHECK constraint must agree, or one of them lies."""
        assert FeedbackRequest(question="A question?", verdict=verdict).verdict == verdict


class TestPromoteRequest:
    def test_labels_default_to_empty_not_to_what_retrieval_returned(self):
        """Candidates are not labels.

        Defaulting the relevant set to the retrieved set would score the
        system against its own output, and every promoted question would
        be one it already passes.
        """
        payload = PromoteFeedbackRequest()
        assert payload.relevant_chunk_ids == []
        assert payload.relevant_doc_ids == []
        assert payload.is_answerable is True

    def test_an_abstention_label_needs_no_chunks(self):
        """Unanswerable is a correct outcome with an empty relevant set."""
        payload = PromoteFeedbackRequest(is_answerable=False)
        assert payload.relevant_chunk_ids == []


class TestFingerprint:
    def test_is_stable_for_one_configuration(self, settings):
        assert answer_fingerprint(settings) == answer_fingerprint(settings)

    def test_defaults_to_the_generator_the_settings_select(self, settings):
        """So the default equals what a live answer would carry."""
        assert answer_fingerprint(settings) == answer_fingerprint(
            settings, settings.generator_spec.label
        )

    def test_changes_when_the_generator_changes(self, settings):
        """Feedback on an answer from another model is a different fact."""
        assert answer_fingerprint(settings, "ollama:other-model") != answer_fingerprint(settings)

    def test_changes_when_retrieval_changes(self, settings):
        """Otherwise a reviewer could not tell stale feedback apart."""
        before = answer_fingerprint(settings)
        object.__setattr__(settings, "final_top_k", settings.final_top_k + 1)
        assert answer_fingerprint(settings) != before

    def test_is_short_enough_for_the_column(self, settings):
        """``config_fingerprint`` is String(64)."""
        assert len(answer_fingerprint(settings)) == 16


class TestReviewQueueItem:
    def test_reports_feedback_from_the_current_configuration_as_actionable(self):
        item = _to_item(make_row(), "fingerprint-a")
        assert item.matches_current_config is True
        assert item.verdict == "wrong"
        assert item.retrieved_chunk_ids == ["abc123:s0001"]

    def test_flags_feedback_from_a_configuration_nobody_runs(self):
        """A reviewer should not spend time on an unreproducible answer."""
        item = _to_item(make_row(), "fingerprint-b")
        assert item.matches_current_config is False

    def test_treats_a_missing_fingerprint_as_actionable(self):
        """An older client sent none; dropping the row would lose the
        complaint entirely, which is worse than reviewing it twice."""
        item = _to_item(make_row(config_fingerprint=""), "fingerprint-b")
        assert item.matches_current_config is True

    def test_survives_null_chunk_id_columns(self):
        """JSONB defaults apply on flush, so an unsaved row has ``None``."""
        row = make_row()
        row.retrieved_chunk_ids = None
        row.cited_chunk_ids = None
        item = _to_item(row, "fingerprint-a")
        assert item.retrieved_chunk_ids == []
        assert item.cited_chunk_ids == []
