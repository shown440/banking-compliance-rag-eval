"""Provider adapters, against a fake transport — no network, no keys.

Why these are worth testing at all: the adapters are the layer that makes
"switch provider with one environment variable" true. The failure they
exist to prevent is silent — a provider whose error mapping is wrong turns
"rate limited, wait" into an unexplained 502, and a provider whose token
accounting is wrong makes a paid run look free in the cost report.

adapter-গুলোই এক লাইন env বদলে provider বদলানো সম্ভব করে। এদের error
mapping ভুল হলে "rate limit, একটু অপেক্ষা করুন"-এর বদলে অজানা 502 আসে, আর
usage ভুল হলে খরচের রিপোর্টে পয়সার কাজ বিনামূল্যে দেখায়।
"""

from __future__ import annotations

import json
from dataclasses import replace

import httpx
import pytest

from src.config import get_settings
from src.exceptions import LLMError, LLMTimeoutError, LLMUnavailableError
from src.providers.llm.cloud import AnthropicClient, GeminiClient, OpenAIClient
from src.providers.llm.ollama import OllamaClient


@pytest.fixture
def spec(settings):
    return settings.generator_spec


def transport(monkeypatch, handler):
    """Route every httpx.Client through a handler, keeping streaming."""
    real_client = httpx.Client

    def factory(*args, **kwargs):
        kwargs.pop("timeout", None)
        return real_client(transport=httpx.MockTransport(handler), timeout=5.0, **kwargs)

    monkeypatch.setattr(httpx, "Client", factory)


class TestOllama:
    def test_sends_one_body_shape_for_both_call_styles(self, spec):
        """Streaming and non-streaming differ by exactly one field.

        Two separately built bodies would drift, and the drift is silent:
        the streamed answer would be produced under different options from
        the measured one.
        """
        client = OllamaClient(spec)
        blocking = client._payload("p", "s", 0.1, 100, stream=False)
        streaming = client._payload("p", "s", 0.1, 100, stream=True)

        assert blocking["stream"] is False
        assert streaming["stream"] is True
        assert {k: v for k, v in blocking.items() if k != "stream"} == {
            k: v for k, v in streaming.items() if k != "stream"
        }
        assert blocking["options"]["num_predict"] == 100
        assert blocking["system"] == "s"

    def test_omits_the_system_field_when_there_is_none(self, spec):
        """Ollama treats an empty system prompt as a real instruction."""
        assert "system" not in OllamaClient(spec)._payload("p", None, 0.1, 10, stream=False)

    def test_reports_exact_token_counts_rather_than_estimating(self, spec, monkeypatch):
        """Ollama reports counts; estimating over them would present a
        guess as a measurement in the cost report."""
        transport(
            monkeypatch,
            lambda request: httpx.Response(
                200,
                json={
                    "response": "  BDT 15,00,000 [1]  ",
                    "prompt_eval_count": 1234,
                    "eval_count": 56,
                    "done_reason": "stop",
                },
            ),
        )
        response = OllamaClient(spec).complete_full("prompt")
        assert response.text == "BDT 15,00,000 [1]"
        assert response.usage.prompt_tokens == 1234
        assert response.usage.completion_tokens == 56
        assert response.usage.estimated is False

    def test_a_missing_model_says_how_to_fix_it(self, spec, monkeypatch):
        """A 404 here means the model was never pulled, which is the most
        common first-run failure and has a one-line fix."""
        transport(monkeypatch, lambda request: httpx.Response(404, json={}))
        with pytest.raises(LLMError, match="ollama pull"):
            OllamaClient(spec)._invoke("p", None, 0.1, 10)

    def test_an_unreachable_daemon_names_the_offline_alternative(self, spec, monkeypatch):
        def refuse(request):
            raise httpx.ConnectError("refused", request=request)

        transport(monkeypatch, refuse)
        with pytest.raises(LLMUnavailableError, match="ollama serve"):
            OllamaClient(spec)._invoke("p", None, 0.1, 10)

    def test_a_timeout_points_at_the_setting_that_governs_it(self, spec, monkeypatch):
        def stall(request):
            raise httpx.ReadTimeout("slow", request=request)

        transport(monkeypatch, stall)
        with pytest.raises(LLMTimeoutError, match="LLM_TIMEOUT_SECONDS"):
            OllamaClient(spec)._invoke("p", None, 0.1, 10)

    def test_streams_pieces_in_order_and_records_usage(self, spec, monkeypatch):
        frames = [
            {"response": "The threshold "},
            {"response": "is BDT 15,00,000 [1]"},
            {"response": "", "done": True, "prompt_eval_count": 900, "eval_count": 12},
        ]
        body = "\n".join(json.dumps(frame) for frame in frames)
        transport(monkeypatch, lambda request: httpx.Response(200, content=body))

        client = OllamaClient(spec)
        pieces = list(client.stream_complete("prompt"))

        assert "".join(pieces) == "The threshold is BDT 15,00,000 [1]"
        assert client.usage.prompt_tokens == 900
        assert client.usage.completion_tokens == 12
        assert client.usage.calls == 1

    def test_one_malformed_frame_does_not_discard_the_answer(self, spec, monkeypatch):
        """Half an answer is still evidence of what the model produced."""
        body = '{"response": "Part one. "}\nnot json\n{"response": "Part two.", "done": true}'
        transport(monkeypatch, lambda request: httpx.Response(200, content=body))
        assert "".join(OllamaClient(spec).stream_complete("p")) == "Part one. Part two."

    def test_declares_its_streaming_honestly(self, spec):
        """`/health` and the UI read this. A provider that cannot stream
        must not be made to look as though it can."""
        from src.providers.llm.echo import EchoClient

        assert OllamaClient(spec).supports_token_streaming is True
        assert EchoClient(spec).supports_token_streaming is False

    def test_the_fallback_yields_the_whole_answer_in_one_piece(self, spec):
        """Not fake deltas on a timer: the first visible token would then
        appear only after the complete answer had already arrived."""
        from src.providers.llm.echo import EchoClient

        pieces = list(EchoClient(spec).stream_complete("[C1] A passage about thresholds."))
        assert len(pieces) == 1

    def test_health_accepts_a_differing_tag(self, spec, monkeypatch):
        """A config of 'llama3.1' must not be reported missing when
        'llama3.1:8b' is pulled."""
        transport(
            monkeypatch,
            lambda request: httpx.Response(
                200, json={"models": [{"name": "llama3.1:8b-instruct-q4"}]}
            ),
        )
        # The configured model is `llama3.1:8b`; a differently tagged build
        # of the same model is present.
        ok, detail = OllamaClient(replace(spec, model="llama3.1:8b")).health()
        assert ok is True
        assert "tag differs" in detail

    def test_health_lists_what_is_available_when_the_model_is_absent(self, spec, monkeypatch):
        transport(
            monkeypatch,
            lambda request: httpx.Response(200, json={"models": [{"name": "something-else"}]}),
        )
        ok, detail = OllamaClient(spec).health()
        assert ok is False
        assert "something-else" in detail

    def test_health_never_raises(self, spec, monkeypatch):
        """It is called from `/health`, which must answer even when every
        dependency is down."""

        def explode(request):
            raise httpx.ConnectError("refused", request=request)

        transport(monkeypatch, explode)
        ok, detail = OllamaClient(spec).health()
        assert ok is False
        assert "unreachable" in detail


class TestCloudErrorMapping:
    """The three failures a user can act on, named as such."""

    @pytest.fixture
    def openai(self, settings, monkeypatch):
        monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-a-real-key")
        get_settings.cache_clear()
        return OpenAIClient(get_settings().generator_spec)

    def test_a_rejected_key_says_which_file_to_fix(self, openai, monkeypatch):
        transport(monkeypatch, lambda request: httpx.Response(401, json={}))
        with pytest.raises(LLMError, match=r"backend/\.env"):
            openai._invoke("p", None, 0.1, 10)

    def test_a_rate_limit_is_called_a_rate_limit(self, openai, monkeypatch):
        """On a free tier this is the normal failure, and 'wait or switch
        to ollama' is actionable where '429' alone is not."""
        transport(monkeypatch, lambda request: httpx.Response(429, json={}))
        with pytest.raises(LLMError, match="rate limit"):
            openai._invoke("p", None, 0.1, 10)

    def test_an_empty_choice_list_is_an_error_not_an_empty_answer(self, openai, monkeypatch):
        """An empty string would be stored as an answer and judged."""
        transport(monkeypatch, lambda request: httpx.Response(200, json={"choices": []}))
        with pytest.raises(LLMError, match="no choices"):
            openai._invoke("p", None, 0.1, 10)

    def test_openai_reports_provider_token_counts(self, openai, monkeypatch):
        transport(
            monkeypatch,
            lambda request: httpx.Response(
                200,
                json={
                    "choices": [{"message": {"content": "An answer [1]"}, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 11, "completion_tokens": 3},
                },
            ),
        )
        response = openai._invoke("p", None, 0.1, 10)
        assert response.text == "An answer [1]"
        assert response.usage.prompt_tokens == 11
        assert response.usage.estimated is False

    def test_gemini_reports_a_safety_block_as_such(self, settings, monkeypatch):
        """Reporting the block reason beats an empty answer with no
        explanation, which looks like the model had nothing to say."""
        monkeypatch.setenv("GEMINI_API_KEY", "test-key")
        get_settings.cache_clear()
        transport(
            monkeypatch,
            lambda request: httpx.Response(
                200, json={"candidates": [], "promptFeedback": {"blockReason": "SAFETY"}}
            ),
        )
        with pytest.raises(LLMError, match="SAFETY"):
            GeminiClient(get_settings().generator_spec)._invoke("p", None, 0.1, 10)

    def test_health_is_false_without_a_key_and_makes_no_request(self, settings, monkeypatch):
        """Calling out with no key would waste a round trip to learn what
        the configuration already says."""
        monkeypatch.setenv("ANTHROPIC_API_KEY", "")
        get_settings.cache_clear()

        def forbidden(request):  # pragma: no cover - must not be called
            raise AssertionError("health must not call out without a key")

        transport(monkeypatch, forbidden)
        ok, detail = AnthropicClient(get_settings().generator_spec).health()
        assert ok is False
        assert "ANTHROPIC_API_KEY" in detail
