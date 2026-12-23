"""Streamed answers: what reaches the client, and in what order.

The property that matters is not speed — it is that nothing unvalidated
is ever presented as a result. A streamed draft bypasses citation parsing
and the monetary-figure check by construction, so the contract is: the
``answer`` event is the result, ``token`` events are a draft, and with
``STREAM_ANSWER_TOKENS`` off no draft leaves the server at all.

এখানে গতির চেয়ে জরুরি হলো: যাচাই না করা কিছু যেন ফলাফল হিসেবে না যায়।
`answer` event-ই ফলাফল, `token` খসড়া, আর setting বন্ধ থাকলে খসড়া সার্ভার
থেকে বেরোয়ই না।
"""

from __future__ import annotations

import json

import pytest

from src.config import get_settings
from src.exceptions import LLMError
from src.llm.client import LLMClient
from src.rag.streaming import answer_event_stream, sse_frame


class FakeUser:
    """Only the fields the audit row reads."""

    id = "00000000-0000-0000-0000-000000000001"
    email = "viewer@example.com"
    role = "viewer"


def events(frames):
    """Parse SSE frames into ``(event, data)`` pairs."""
    parsed = []
    for frame in frames:
        lines = frame.strip().split("\n")
        name = lines[0].removeprefix("event: ")
        data = json.loads(lines[1].removeprefix("data: "))
        parsed.append((name, data))
    return parsed


class TestFraming:
    def test_payload_is_one_line(self):
        """A newline inside `data:` terminates the field.

        A pretty-printed payload would arrive as several truncated frames,
        and the client would see malformed JSON rather than an answer.
        """
        frame = sse_frame("answer", {"answer": {"text": "a", "list": [1, 2]}})
        body = frame.split("\n")[1]
        assert body.startswith("data: ")
        assert "\n" not in body
        assert frame.endswith("\n\n")

    def test_names_the_event(self):
        assert sse_frame("stage", {"stage": "retrieving"}).startswith("event: stage\n")

    def test_serialises_what_json_cannot(self):
        """`default=str` keeps a Decimal or a datetime from killing the
        stream mid-answer, which would look like a network failure."""
        from decimal import Decimal

        frame = sse_frame("answer", {"amount": Decimal("15.00")})
        assert "15.00" in frame


@pytest.fixture
def stream_kwargs(pipeline, settings):
    return {
        "question": "What is the cash transaction reporting threshold?",
        "pipeline": pipeline,
        "settings": settings,
        "user": FakeUser(),
        "use_cache": False,
    }


class TestEventStream:
    def test_reports_the_stages_and_ends_exactly_once(self, stream_kwargs, monkeypatch):
        # The audit row needs a database; the stream's own session is
        # patched out so the event contract can be tested without one.
        recorded = _silence_audit(monkeypatch)
        names = [name for name, _ in events(answer_event_stream(**stream_kwargs))]

        assert names[0] == "stage"
        assert names.count("done") == 1
        assert names[-1] == "done"
        assert "passages" in names
        assert "answer" in names
        assert recorded["count"] == 1

    def test_sends_the_evidence_before_the_answer(self, stream_kwargs, monkeypatch):
        """A reader can start checking the passages while the model is
        still writing. That ordering is the endpoint's whole purpose."""
        _silence_audit(monkeypatch)
        names = [name for name, _ in events(answer_event_stream(**stream_kwargs))]
        assert names.index("passages") < names.index("answer")

    def test_sends_no_draft_unless_it_is_enabled(self, stream_kwargs, monkeypatch):
        """The default. Nothing in a draft has been checked yet."""
        _silence_audit(monkeypatch)
        assert stream_kwargs["settings"].stream_answer_tokens is False
        names = [name for name, _ in events(answer_event_stream(**stream_kwargs))]
        assert "token" not in names

    def test_sends_a_draft_when_it_is_enabled(self, stream_kwargs, monkeypatch):
        _silence_audit(monkeypatch)
        monkeypatch.setenv("STREAM_ANSWER_TOKENS", "true")
        get_settings.cache_clear()
        stream_kwargs["settings"] = get_settings()

        pairs = events(answer_event_stream(**stream_kwargs))
        drafts = [data["draft"] for name, data in pairs if name == "token"]
        answer = next(data["answer"] for name, data in pairs if name == "answer")

        assert drafts
        # The draft is a prefix of the validated answer, not a different
        # text: a client that showed the draft must be able to replace it
        # without the answer appearing to change its mind.
        assert "".join(drafts).strip() == answer["answer"].strip()

    def test_the_answer_event_carries_the_validated_answer(self, stream_kwargs, monkeypatch):
        """Citations and the monetary-figure check run on the complete
        text, so they can only appear on this event."""
        _silence_audit(monkeypatch)
        pairs = events(answer_event_stream(**stream_kwargs))
        answer = next(data["answer"] for name, data in pairs if name == "answer")

        assert "citations" in answer
        assert "unsupported_amounts" in answer
        assert answer["config_fingerprint"]
        assert answer["total_ms"] > 0

    def test_a_provider_failure_becomes_an_abstention_not_a_broken_stream(
        self, stream_kwargs, monkeypatch
    ):
        """Once the response has started the status code is fixed, so an
        exception would reach the browser as a truncated connection."""
        _silence_audit(monkeypatch)

        class BrokenClient(LLMClient):
            provider_name = "broken"

            def _invoke(self, prompt, system, temperature, max_tokens):
                raise LLMError("the model is on fire")

            def stream_complete(self, prompt, system=None, temperature=None, max_tokens=None):
                raise LLMError("the model is on fire")
                yield  # pragma: no cover - unreachable, keeps this a generator

            def health(self):
                return False, "down"

        pipeline = stream_kwargs["pipeline"]
        pipeline.generator.client = BrokenClient(stream_kwargs["settings"].generator_spec)

        pairs = events(answer_event_stream(**stream_kwargs))
        names = [name for name, _ in pairs]
        answer = next(data["answer"] for name, data in pairs if name == "answer")

        assert names[-1] == "done"
        assert answer["abstained"] is True
        assert answer["abstain_reason"] == "llm_unavailable"

    def test_an_empty_index_ends_the_stream_with_an_error_event(
        self, embedder, settings, monkeypatch
    ):
        """An error event, then done — never a half-written stream."""
        _silence_audit(monkeypatch)
        from src.providers.vector_store import make_store
        from src.rag.service import RAGPipeline

        empty = RAGPipeline(
            make_store("memory"),
            embedder=embedder,
            use_hybrid=False,
            use_rerank=False,
            enable_generation=True,
            settings=settings,
        )
        pairs = events(
            answer_event_stream(
                question="Anything at all?",
                pipeline=empty,
                settings=settings,
                user=FakeUser(),
                use_cache=False,
            )
        )
        names = [name for name, _ in pairs]
        assert "error" in names
        assert names[-1] == "done"
        code = next(data["code"] for name, data in pairs if name == "error")
        assert code


def _silence_audit(monkeypatch):
    """Replace the stream's own session with a no-op.

    The audit write deliberately opens its own session, because the
    request's session is closed before a streaming body runs. The unit
    suite has no database, so the call is counted rather than performed —
    the assertion that it happens exactly once still holds.
    """
    import contextlib

    counter = {"count": 0}

    class NullSession:
        def add(self, *_args, **_kwargs):
            return None

        def flush(self):
            return None

        def execute(self, *_args, **_kwargs):
            raise AssertionError("the streamed audit path must not query")

    @contextlib.contextmanager
    def fake_scope():
        counter["count"] += 1
        yield NullSession()

    class NullAudit:
        def __init__(self, _session):
            pass

        def record(self, *_args, **_kwargs):
            return None

    monkeypatch.setattr("src.rag.streaming.session_scope", fake_scope)
    monkeypatch.setattr("src.rag.streaming.AuditService", NullAudit)
    return counter
