"""Provider-agnostic LLM access.

The contract every provider implements is deliberately tiny — two methods
— because the surface an application needs from a language model is small,
and a thin surface is what makes "switch provider with one environment
variable" true rather than aspirational.

    complete(prompt, system) -> str
    complete_json(prompt, system) -> dict

``complete_json`` exists separately because the evaluation judge needs
structured output, and every provider gets that wrong in its own way:
some wrap JSON in Markdown fences, some prepend prose, some support a
native JSON mode. Normalising that once here means the judge code is
provider-agnostic and the parsing bug is fixed in one place.

একটাই পাতলা interface, তাই `.env`-এ এক লাইন বদলালেই অন্য provider-এ চলে।
JSON parsing আলাদা, কারণ প্রতিটা provider নিজের মতো করে ভুল করে।
"""

from __future__ import annotations

import json
import re
import time
from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass, field

from src.common.logging import get_logger
from src.config import LLMSpec
from src.constants import CHARS_PER_TOKEN_ESTIMATE
from src.exceptions import LLMError

log = get_logger(__name__)

#: Matches a ```json ... ``` fence, with or without the language tag.
_JSON_FENCE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL)


@dataclass(slots=True)
class Usage:
    """Token accounting for one call, or accumulated over many.

    Token counts are **reported by the provider where available and
    estimated otherwise**, and ``estimated`` records which. Ollama reports
    exact counts; a character-based estimate is used only as a fallback.
    The distinction is kept because the cost report must not present a
    guess as a measurement.

    টোকেন সংখ্যা provider দিলে সেটাই, না দিলে অনুমান — আর কোনটা সেটা
    `estimated` ফিল্ডে লেখা থাকে, যাতে অনুমানকে মাপ বলে দেখানো না হয়।
    """

    prompt_tokens: int = 0
    completion_tokens: int = 0
    calls: int = 0
    estimated: bool = False
    latency_ms: float = 0.0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    def add(self, other: Usage) -> None:
        self.prompt_tokens += other.prompt_tokens
        self.completion_tokens += other.completion_tokens
        self.calls += other.calls
        self.latency_ms += other.latency_ms
        self.estimated = self.estimated or other.estimated


def estimate_tokens(text: str) -> int:
    """Character-based token estimate.

    Used only to PROJECT spend before a paid run, and deliberately
    conservative: real English averages nearer 4 characters per token, and
    this uses 3.5, so the projection over-estimates. A cost guard that
    under-estimates is worse than useless — it would let through exactly
    the run it exists to stop.
    """
    return max(1, int(len(text) / CHARS_PER_TOKEN_ESTIMATE))


@dataclass
class LLMResponse:
    text: str
    usage: Usage = field(default_factory=Usage)
    model: str = ""
    provider: str = ""
    finish_reason: str = ""


class LLMClient(ABC):
    """Base class for every provider adapter.

    Subclasses implement :meth:`_invoke`. Retries, timing, usage
    aggregation and JSON extraction are handled here once, so a new
    provider is roughly thirty lines and cannot forget to implement
    backoff.
    """

    provider_name: str = "abstract"
    #: True only where :meth:`stream_complete` is genuinely incremental.
    #: Reported on ``/health`` so a reader can tell whether the streaming
    #: they are watching is real or a single piece delivered at the end.
    supports_token_streaming: bool = False

    def __init__(self, spec: LLMSpec) -> None:
        self.spec = spec
        self.usage = Usage()

    @property
    def model(self) -> str:
        return self.spec.model

    @property
    def label(self) -> str:
        return self.spec.label

    @property
    def costs_money(self) -> bool:
        return self.provider_name in {"openai", "anthropic", "gemini"}

    # ── Provider hook ────────────────────────────────────────────────

    @abstractmethod
    def _invoke(
        self, prompt: str, system: str | None, temperature: float, max_tokens: int
    ) -> LLMResponse:
        """Perform one call. Raise :class:`LLMError` on failure."""

    @abstractmethod
    def health(self) -> tuple[bool, str]:
        """Is the provider reachable? Must never raise."""

    # ── Public API ───────────────────────────────────────────────────

    def complete(
        self,
        prompt: str,
        system: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> str:
        """Generate text, retrying transient failures with backoff."""
        return self.complete_full(prompt, system, temperature, max_tokens).text

    def complete_full(
        self,
        prompt: str,
        system: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> LLMResponse:
        """As :meth:`complete`, but returns usage and metadata too."""
        temp = self.spec.temperature if temperature is None else temperature
        limit = max_tokens or self.spec.max_tokens
        last_error: Exception | None = None

        for attempt in range(self.spec.max_retries + 1):
            started = time.perf_counter()
            try:
                response = self._invoke(prompt, system, temp, limit)
            except LLMError as exc:
                last_error = exc
                if attempt >= self.spec.max_retries:
                    break
                # Exponential backoff. A provider under load recovers given
                # a moment; hammering it immediately does not help, and on a
                # paid provider every retry is billable.
                delay = (2.0**attempt) * 2.0
                log.warning(
                    "%s call failed (attempt %d/%d): %s — retrying in %.0fs",
                    self.label,
                    attempt + 1,
                    self.spec.max_retries + 1,
                    exc,
                    delay,
                )
                time.sleep(delay)
                continue

            response.usage.latency_ms = (time.perf_counter() - started) * 1000
            response.usage.calls = 1
            if response.usage.prompt_tokens == 0:
                response.usage.prompt_tokens = estimate_tokens((system or "") + prompt)
                response.usage.completion_tokens = estimate_tokens(response.text)
                response.usage.estimated = True
            self.usage.add(response.usage)
            return response

        raise LLMError(
            f"{self.label} failed after {self.spec.max_retries + 1} attempts: {last_error}"
        ) from last_error

    def stream_complete(
        self,
        prompt: str,
        system: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> Iterator[str]:
        """Yield the completion in pieces as the model produces it.

        The base implementation is a **truthful fallback, not a
        simulation**: it performs one ordinary call and yields the whole
        answer as a single piece. It does not split the finished text into
        fake deltas on a timer, which would make a provider that cannot
        stream look as though it can — and would mean the first visible
        token appeared only after the complete answer had already arrived.

        Callers that care about the difference read
        :attr:`supports_token_streaming`.

        base implementation সত্যি কথাই বলে: একটাই call করে পুরো উত্তর এক
        টুকরোয় দেয়। সাজিয়ে নকল delta বানায় না — তাতে যে provider stream
        করতে পারে না, সেটাও পারে বলে মনে হতো।

        Retries, usage accounting and timing are handled by
        :meth:`complete_full`, so a streaming provider overriding this
        method must record usage itself.
        """
        yield self.complete(prompt, system, temperature, max_tokens)

    def complete_json(
        self,
        prompt: str,
        system: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> dict:
        """Generate and parse a JSON object.

        Tolerant by necessity. Smaller local models wrap JSON in Markdown
        fences, add a sentence of preamble, or both. The judge's output is
        structured data, and failing the whole evaluation because a model
        said "Here is the JSON:" first would be a self-inflicted wound.
        """
        raw = self.complete(prompt, system, temperature, max_tokens)
        return extract_json(raw, context=self.label)


def extract_json(raw: str, context: str = "") -> dict:
    """Pull a JSON object out of model output. Three strategies, in order.

    1. Parse the whole string — the happy path.
    2. Strip a Markdown code fence and parse what is inside.
    3. Take the outermost ``{...}`` span and parse that.

    Raises :class:`LLMError` only when all three fail, with the raw text
    truncated into the message so the failure is diagnosable without
    re-running the model.
    """
    text = raw.strip()
    if not text:
        raise LLMError(f"{context}: empty response where JSON was expected")

    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    fenced = _JSON_FENCE.search(text)
    if fenced:
        try:
            parsed = json.loads(fenced.group(1))
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

    start, end = text.find("{"), text.rfind("}")
    if 0 <= start < end:
        try:
            parsed = json.loads(text[start : end + 1])
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

    raise LLMError(
        f"{context}: could not parse JSON from the response. First 300 characters: {text[:300]!r}"
    )
