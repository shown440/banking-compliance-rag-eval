"""Gemini, OpenAI and Anthropic adapters.

Three providers in one module because they are structurally the same
thing: an HTTPS POST with a bearer-style credential, a message list, and a
usage block in the reply. Splitting them into three files would triple the
boilerplate without separating any real concern.

Each reports **exact** token usage from the provider's own response, so
the cost report for a paid run is a measurement rather than an estimate.

Setup for each provider is documented in ENGINEERING-GUIDE.md §7.10.
প্রতিটা provider-এর setup ধাপ ENGINEERING-GUIDE.md §7.10-এ লেখা আছে।
"""

from __future__ import annotations

import httpx

from src.common.logging import get_logger
from src.config import LLMSpec, get_settings
from src.exceptions import LLMError, LLMTimeoutError, LLMUnavailableError
from src.llm.client import LLMClient, LLMResponse, Usage

log = get_logger(__name__)


def _request(
    url: str,
    *,
    headers: dict[str, str],
    payload: dict[str, object],
    timeout: int,
    label: str,
    params: dict[str, str] | None = None,
) -> dict:
    """Shared POST with uniform error translation.

    Every provider's failures are mapped onto this project's three
    categories — unavailable, timeout, error — so calling code never has
    to know which vendor it is talking to. The 429 case is called out
    explicitly because on a free tier it is the normal failure, and
    "rate limited, wait" is actionable where "502" is not.
    """
    try:
        with httpx.Client(timeout=timeout) as client:
            response = client.post(url, headers=headers, json=payload, params=params)
    except httpx.ConnectError as exc:
        raise LLMUnavailableError(f"Cannot reach {label}: {exc}") from exc
    except httpx.TimeoutException as exc:
        raise LLMTimeoutError(f"{label} timed out after {timeout}s") from exc

    if response.status_code == 401:
        raise LLMError(f"{label} rejected the API key (401). Check the key in backend/.env.")
    if response.status_code == 429:
        raise LLMError(
            f"{label} rate limit reached (429). On a free tier this is normal — "
            "wait, lower the request rate, or switch LLM_PROVIDER to 'ollama'."
        )
    if response.status_code >= 400:
        raise LLMError(f"{label} returned {response.status_code}: {response.text[:300]}")

    return response.json()


class GeminiClient(LLMClient):
    """Google Gemini via the Generative Language REST API."""

    provider_name = "gemini"
    _ENDPOINT = "https://generativelanguage.googleapis.com/v1beta"

    def __init__(self, spec: LLMSpec) -> None:
        super().__init__(spec)
        self._key = get_settings().gemini_api_key

    def _invoke(
        self, prompt: str, system: str | None, temperature: float, max_tokens: int
    ) -> LLMResponse:
        payload: dict[str, object] = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
            },
        }
        if system:
            # A dedicated system field, not a prefixed user turn: the model
            # weights system instructions differently, and the citation
            # rules in this project's prompt belong there.
            payload["systemInstruction"] = {"parts": [{"text": system}]}

        data = _request(
            f"{self._ENDPOINT}/models/{self.spec.model}:generateContent",
            headers={"Content-Type": "application/json"},
            params={"key": self._key},
            payload=payload,
            timeout=self.spec.timeout_seconds,
            label=f"Gemini ({self.spec.model})",
        )

        candidates = data.get("candidates") or []
        if not candidates:
            # Usually a safety block. Reporting it as such is far more
            # useful than an empty answer with no explanation.
            reason = (data.get("promptFeedback") or {}).get("blockReason", "unknown")
            raise LLMError(f"Gemini returned no candidate (reason: {reason})")

        parts = (candidates[0].get("content") or {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts).strip()
        meta = data.get("usageMetadata") or {}

        return LLMResponse(
            text=text,
            usage=Usage(
                prompt_tokens=int(meta.get("promptTokenCount", 0)),
                completion_tokens=int(meta.get("candidatesTokenCount", 0)),
                estimated=False,
            ),
            model=self.spec.model,
            provider=self.provider_name,
            finish_reason=str(candidates[0].get("finishReason", "")),
        )

    def health(self) -> tuple[bool, str]:
        if not self._key:
            return False, "GEMINI_API_KEY is not set"
        try:
            with httpx.Client(timeout=8.0) as client:
                response = client.get(f"{self._ENDPOINT}/models", params={"key": self._key})
            return (response.status_code == 200), (
                "ok" if response.status_code == 200 else f"HTTP {response.status_code}"
            )
        except Exception as exc:
            return False, f"{type(exc).__name__}"


class OpenAIClient(LLMClient):
    """OpenAI, or any API exposing the same chat-completions shape.

    ``OPENAI_BASE_URL`` is configurable precisely so that an
    OpenAI-compatible endpoint — vLLM, LM Studio, a gateway, Azure —
    works without a new adapter.
    """

    provider_name = "openai"

    def __init__(self, spec: LLMSpec) -> None:
        super().__init__(spec)
        settings = get_settings()
        self._key = settings.openai_api_key
        self._base = settings.openai_base_url.rstrip("/")

    def _invoke(
        self, prompt: str, system: str | None, temperature: float, max_tokens: int
    ) -> LLMResponse:
        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        data = _request(
            f"{self._base}/chat/completions",
            headers={
                "Authorization": f"Bearer {self._key}",
                "Content-Type": "application/json",
            },
            payload={
                "model": self.spec.model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            },
            timeout=self.spec.timeout_seconds,
            label=f"OpenAI ({self.spec.model})",
        )

        choices = data.get("choices") or []
        if not choices:
            raise LLMError("OpenAI returned no choices")
        usage = data.get("usage") or {}

        return LLMResponse(
            text=(choices[0].get("message") or {}).get("content", "").strip(),
            usage=Usage(
                prompt_tokens=int(usage.get("prompt_tokens", 0)),
                completion_tokens=int(usage.get("completion_tokens", 0)),
                estimated=False,
            ),
            model=self.spec.model,
            provider=self.provider_name,
            finish_reason=str(choices[0].get("finish_reason", "")),
        )

    def health(self) -> tuple[bool, str]:
        if not self._key:
            return False, "OPENAI_API_KEY is not set"
        try:
            with httpx.Client(timeout=8.0) as client:
                response = client.get(
                    f"{self._base}/models",
                    headers={"Authorization": f"Bearer {self._key}"},
                )
            return (response.status_code == 200), (
                "ok" if response.status_code == 200 else f"HTTP {response.status_code}"
            )
        except Exception as exc:
            return False, f"{type(exc).__name__}"


class AnthropicClient(LLMClient):
    """Anthropic Claude via the Messages API."""

    provider_name = "anthropic"
    _ENDPOINT = "https://api.anthropic.com/v1/messages"
    _API_VERSION = "2023-06-01"

    def __init__(self, spec: LLMSpec) -> None:
        super().__init__(spec)
        self._key = get_settings().anthropic_api_key

    def _invoke(
        self, prompt: str, system: str | None, temperature: float, max_tokens: int
    ) -> LLMResponse:
        payload: dict[str, object] = {
            "model": self.spec.model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system:
            # Top-level `system`, not a message — the Messages API treats
            # it as a distinct field rather than a conversation turn.
            payload["system"] = system

        data = _request(
            self._ENDPOINT,
            headers={
                "x-api-key": self._key,
                "anthropic-version": self._API_VERSION,
                "Content-Type": "application/json",
            },
            payload=payload,
            timeout=self.spec.timeout_seconds,
            label=f"Anthropic ({self.spec.model})",
        )

        blocks = data.get("content") or []
        text = "".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip()
        usage = data.get("usage") or {}

        return LLMResponse(
            text=text,
            usage=Usage(
                prompt_tokens=int(usage.get("input_tokens", 0)),
                completion_tokens=int(usage.get("output_tokens", 0)),
                estimated=False,
            ),
            model=self.spec.model,
            provider=self.provider_name,
            finish_reason=str(data.get("stop_reason", "")),
        )

    def health(self) -> tuple[bool, str]:
        if not self._key:
            return False, "ANTHROPIC_API_KEY is not set"
        # A minimal billable call is the only reliable reachability probe
        # here, and a health check must not spend money. Credential
        # presence is reported instead, and the distinction is stated.
        return True, "key present (not verified — a probe would be billable)"
