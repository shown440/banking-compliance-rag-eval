"""Cost estimation and the pre-flight spend guard.

The evaluation harness is where money disappears. A 40-question full
evaluation is about 80 LLM calls — one answer and one judgement each. An
ablation across six configurations multiplies that. On a paid provider an
afternoon of tuning becomes a real invoice, and the failure mode is
silent: nothing breaks, the bill simply arrives later.

So the harness **projects spend before it runs** and refuses to start
above the configured ceiling. Two properties make that worth having:

* the guard itself costs nothing to trip — it runs before the first call;
* the projection deliberately over-estimates, because a guard that
  under-estimates would let through exactly the run it exists to prevent.

Local providers are free and the guard reports $0 for them, rather than
being bypassed — so the cost report is always present and always says
something true.

eval চালানোর আগেই খরচের হিসাব করা হয়, আর সীমার বেশি হলে শুরুই হয় না।
অনুমান ইচ্ছাকৃতভাবে বেশি ধরা হয় — কম ধরলে guard-এর কোনো মানে থাকে না।
"""

from __future__ import annotations

from dataclasses import dataclass

from src.common.logging import get_logger
from src.config import LLMSpec, Settings, get_settings
from src.exceptions import CostGuardError
from src.harness.schemas import CostReport

log = get_logger(__name__)

#: Model-name fragment → (settings attribute for input price, for output).
#: Matched by substring so "gpt-4o-mini-2024-07-18" resolves correctly
#: without a new entry for every dated snapshot. Order matters: the more
#: specific fragment must come first, or "gpt-4o" would match the mini.
_PRICE_TABLE: tuple[tuple[str, str, str], ...] = (
    ("gpt-4o-mini", "price_openai_gpt_4o_mini_in", "price_openai_gpt_4o_mini_out"),
    ("gpt-4o", "price_openai_gpt_4o_in", "price_openai_gpt_4o_out"),
    ("haiku", "price_anthropic_haiku_in", "price_anthropic_haiku_out"),
    ("opus", "price_anthropic_opus_in", "price_anthropic_opus_out"),
    ("sonnet", "price_anthropic_opus_in", "price_anthropic_opus_out"),
    ("flash", "price_gemini_flash_in", "price_gemini_flash_out"),
    ("gemini-2.5-pro", "price_gemini_pro_in", "price_gemini_pro_out"),
    ("gemini", "price_gemini_flash_in", "price_gemini_flash_out"),
)

#: Providers that cannot bill you.
FREE_PROVIDERS = frozenset({"ollama", "echo"})


@dataclass(frozen=True, slots=True)
class Price:
    """USD per one million tokens."""

    input_per_mtok: float
    output_per_mtok: float

    def cost_usd(self, prompt_tokens: int, completion_tokens: int) -> float:
        return (
            prompt_tokens * self.input_per_mtok + completion_tokens * self.output_per_mtok
        ) / 1_000_000


def price_for(spec: LLMSpec, settings: Settings | None = None) -> Price:
    """Look up pricing for a model. Free providers return zero."""
    if spec.provider in FREE_PROVIDERS:
        return Price(0.0, 0.0)

    s = settings or get_settings()
    model = spec.model.lower()
    for fragment, input_attr, output_attr in _PRICE_TABLE:
        if fragment in model:
            return Price(float(getattr(s, input_attr)), float(getattr(s, output_attr)))

    # An unrecognised paid model is priced pessimistically rather than at
    # zero. Treating an unknown model as free is how a guard gets
    # silently bypassed by a model rename.
    log.warning(
        "No price entry for '%s' — assuming the most expensive configured rate. "
        "Add it to the PRICE_* block in backend/.env for an accurate estimate.",
        spec.model,
    )
    return Price(float(s.price_anthropic_opus_in), float(s.price_anthropic_opus_out))


@dataclass
class CostEstimate:
    calls: int
    prompt_tokens: int
    completion_tokens: int
    usd: float
    provider: str
    model: str

    @property
    def is_free(self) -> bool:
        return self.usd == 0.0


def estimate_run(
    *,
    n_questions: int,
    specs: list[LLMSpec],
    mean_prompt_chars: int,
    mean_completion_tokens: int = 300,
    settings: Settings | None = None,
) -> CostEstimate:
    """Project the spend of an evaluation run before it starts.

    ``specs`` is every model the run will invoke — typically the generator
    and the judge. The judge's sample count is accounted for by the caller
    passing its spec more than once, which keeps this function free of
    assumptions about how the harness is configured.
    """
    s = settings or get_settings()
    from src.llm.client import estimate_tokens  # local import avoids a cycle

    prompt_tokens_each = estimate_tokens("x" * max(mean_prompt_chars, 1))
    total_usd = 0.0
    total_prompt = 0
    total_completion = 0

    for spec in specs:
        price = price_for(spec, s)
        prompt_total = prompt_tokens_each * n_questions
        completion_total = mean_completion_tokens * n_questions
        total_prompt += prompt_total
        total_completion += completion_total
        total_usd += price.cost_usd(prompt_total, completion_total)

    return CostEstimate(
        calls=n_questions * len(specs),
        prompt_tokens=total_prompt,
        completion_tokens=total_completion,
        usd=round(total_usd, 6),
        provider=",".join(sorted({sp.provider for sp in specs})),
        model=",".join(sorted({sp.model for sp in specs})),
    )


def enforce_guard(estimate: CostEstimate, settings: Settings | None = None) -> None:
    """Raise :class:`CostGuardError` if the projection exceeds the ceiling.

    Called before the first LLM call of any evaluation or ablation run.
    A free projection always passes, so a local run is never blocked by a
    guard it has no reason to be subject to.
    """
    s = settings or get_settings()
    if not s.cost_guard_enabled or estimate.is_free:
        return

    if estimate.usd > s.max_spend_usd_per_run:
        raise CostGuardError(estimate.usd, s.max_spend_usd_per_run, estimate.calls)

    log.info(
        "Cost guard: %d calls projected at $%.4f, within the $%.2f ceiling",
        estimate.calls,
        estimate.usd,
        s.max_spend_usd_per_run,
    )


def build_report(*, clients: list[object], settings: Settings | None = None) -> CostReport:
    """Actual cost of a completed run, from each client's recorded usage.

    This is the figure published in a report: computed from token counts
    the providers themselves returned, not from the pre-flight estimate.
    An estimate and a measurement are different things and are never
    presented as the same thing.
    """
    s = settings or get_settings()
    total_usd = 0.0
    calls = 0
    prompt_tokens = 0
    completion_tokens = 0
    providers: set[str] = set()

    for client in clients:
        usage = getattr(client, "usage", None)
        spec = getattr(client, "spec", None)
        if usage is None or spec is None:
            continue
        calls += usage.calls
        prompt_tokens += usage.prompt_tokens
        completion_tokens += usage.completion_tokens
        providers.add(spec.label)
        total_usd += price_for(spec, s).cost_usd(usage.prompt_tokens, usage.completion_tokens)

    return CostReport(
        llm_calls=calls,
        prompt_tokens_estimated=prompt_tokens,
        completion_tokens_estimated=completion_tokens,
        estimated_usd=round(total_usd, 6),
        is_zero_cost=total_usd == 0.0,
        provider=" + ".join(sorted(providers)),
    )
