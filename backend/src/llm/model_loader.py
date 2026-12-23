"""Build an LLM client from a resolved spec. The single branch point.

Nothing else in the codebase names a provider class. Adding a provider
means one new adapter and one line here — which is what makes the claim
in the README ("switch provider with one environment variable") hold.

Also implements the optional fallback: if the primary provider is
unreachable, a configured ``LLM_FALLBACK_PROVIDER`` is tried before the
call fails. This is what keeps a public demo alive when a cloud key
expires — cloud primary, local fallback — and it logs loudly, because an
answer produced by a different model than the one configured must never
be a silent substitution.

fallback হলে লগে স্পষ্ট করে লেখা হয় — কোন মডেল উত্তর দিল সেটা গোপন থাকলে
eval-এর ফলাফলই অবিশ্বাস্য হয়ে যায়।
"""

from __future__ import annotations

from dataclasses import replace

from src.common.logging import get_logger
from src.config import LLMSpec, Settings, get_settings
from src.exceptions import ConfigurationError, LLMUnavailableError
from src.llm.client import LLMClient, LLMResponse
from src.providers.llm.cloud import AnthropicClient, GeminiClient, OpenAIClient
from src.providers.llm.echo import EchoClient
from src.providers.llm.ollama import OllamaClient

log = get_logger(__name__)

_REGISTRY: dict[str, type[LLMClient]] = {
    "ollama": OllamaClient,
    "gemini": GeminiClient,
    "openai": OpenAIClient,
    "anthropic": AnthropicClient,
    "echo": EchoClient,
}

AVAILABLE_PROVIDERS = tuple(sorted(_REGISTRY))


class FallbackClient(LLMClient):
    """Wraps a primary client and falls back on unavailability.

    Only :class:`LLMUnavailableError` triggers the fallback. A rate limit
    or a malformed request would fail identically on the second provider,
    and retrying those elsewhere just doubles the failure latency.
    """

    provider_name = "fallback"

    def __init__(self, primary: LLMClient, secondary: LLMClient) -> None:
        super().__init__(primary.spec)
        self.primary = primary
        self.secondary = secondary
        self.active = primary

    @property
    def label(self) -> str:
        return self.active.label

    def _invoke(
        self, prompt: str, system: str | None, temperature: float, max_tokens: int
    ) -> LLMResponse:
        try:
            response = self.primary._invoke(prompt, system, temperature, max_tokens)
            self.active = self.primary
            return response
        except LLMUnavailableError as exc:
            log.warning(
                "Primary provider %s unavailable (%s) — falling back to %s. "
                "The answer below comes from the FALLBACK model.",
                self.primary.label,
                exc,
                self.secondary.label,
            )
            self.active = self.secondary
            return self.secondary._invoke(prompt, system, temperature, max_tokens)

    def health(self) -> tuple[bool, str]:
        ok, detail = self.primary.health()
        if ok:
            return True, detail
        secondary_ok, secondary_detail = self.secondary.health()
        if secondary_ok:
            return True, f"primary down ({detail}); fallback {self.secondary.label} ok"
        return False, f"primary: {detail}; fallback: {secondary_detail}"


def build_client(spec: LLMSpec, settings: Settings | None = None) -> LLMClient:
    """Instantiate the adapter for ``spec``, wrapping it if a fallback is set."""
    s = settings or get_settings()
    client_class = _REGISTRY.get(spec.provider)
    if client_class is None:
        raise ConfigurationError(
            f"Unknown LLM provider '{spec.provider}'. Valid: {', '.join(AVAILABLE_PROVIDERS)}."
        )

    primary = client_class(spec)

    fallback_name = (s.llm_fallback_provider or "").strip().lower()
    if not fallback_name or fallback_name == spec.provider:
        return primary

    fallback_class = _REGISTRY.get(fallback_name)
    if fallback_class is None:
        log.warning(
            "LLM_FALLBACK_PROVIDER='%s' is not a known provider — ignoring it.",
            fallback_name,
        )
        return primary

    fallback_spec = replace(
        spec,
        provider=fallback_name,  # type: ignore[arg-type]
        model=s.model_for(fallback_name, spec.tier),
    )
    return FallbackClient(primary, fallback_class(fallback_spec))


def build_generator(settings: Settings | None = None) -> LLMClient:
    """The client that answers user questions."""
    s = settings or get_settings()
    return build_client(s.generator_spec, s)


def build_judge(settings: Settings | None = None) -> LLMClient:
    """The client that grades answers — never the one that wrote them.

    Configured separately so it can be pointed at a different model
    family. A model grading its own output shares its blind spots and
    prefers its own phrasing, which inflates the faithfulness score. That
    is the single biggest credibility weakness of LLM-as-judge, and
    pointing the judge elsewhere is the cheapest available mitigation.
    """
    s = settings or get_settings()
    client = build_client(s.judge_spec, s)
    if not s.judge_is_independent:
        log.warning(
            "Judge and generator are the same model (%s). Faithfulness scores "
            "will be optimistic — a model prefers its own output. Set "
            "JUDGE_MODEL or JUDGE_PROVIDER to a different model, or disclose "
            "this wherever the score is published.",
            s.judge_spec.label,
        )
    return client
