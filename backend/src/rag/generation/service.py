"""Answer generation: orchestrates the stages, owns no calculation.

Three properties this layer guarantees, each because its absence is a
specific, observed failure in compliance question answering.

1. **Citations resolve to real passages.** Markers are parsed back to the
   chunks actually supplied; a marker pointing outside that set is
   dropped, not resolved. A fabricated citation is worse than no citation,
   because it looks verifiable.
   → :mod:`src.rag.generation.citations`

2. **The system can decline.** If nothing retrieved clears the relevance
   floor, it abstains *before* paying for inference. "I could not find
   this in the provided documents" is a correct answer, and roughly a
   fifth of the golden set exists to measure how often it is given.
   → :mod:`src.rag.generation.validation`

3. **Monetary figures are checked against the context.** An amount in the
   answer that appears in no retrieved passage is a hallucinated figure —
   in a compliance answer the single most damaging error, because it is
   precisely the part a reader will act on.
   → :mod:`src.guardrails.validators.monetary_figures`

তিন নম্বরটা সবচেয়ে গুরুত্বপূর্ণ: উত্তরে যে টাকার অঙ্ক আছে, সেটা context-এ
আছে কি না যাচাই করা হয়। না থাকলে সেটা বানানো সংখ্যা — আর compliance
উত্তরে বানানো threshold-ই সবচেয়ে বিপজ্জনক ভুল।

Each of those checks lives in its own module. This one assembles them in
order and records what happened, so a reader can follow the whole decision
path here and then read any single check in isolation.
"""

from __future__ import annotations

import time
from collections.abc import Generator

from src.common.hashing import cache_key
from src.common.logging import get_logger
from src.common.metrics import guardrail_suppressions
from src.config import Settings, get_settings
from src.constants import INSUFFICIENT_CONTEXT_SENTINEL
from src.exceptions import LLMError
from src.guardrails.validators.monetary_figures import unsupported_amounts
from src.llm import prompts
from src.llm.client import LLMClient
from src.rag.constants import AbstainReason
from src.rag.generation.citations import parse_citations
from src.rag.generation.context_builder import build_context
from src.rag.generation.schemas import Answer
from src.rag.generation.validation import should_abstain
from src.rag.schemas import Retrieved

log = get_logger(__name__)


def answer_fingerprint(settings: Settings, generator_label: str | None = None) -> str:
    """The fingerprint recorded on answers produced under ``settings``.

    A free function and not only a method, because two callers need this
    value without an LLM client in hand: the feedback review queue, which
    must say whether a complaint is still reproducible, and anything
    comparing a stored answer against the configuration now in force.
    Constructing a client merely to read its label would open a
    connection to the model just to compute a hash.

    LLM client ছাড়াই এই মান দরকার হয় — যেমন feedback queue-কে বলতে হয়
    অভিযোগটা এখনও একই configuration-এ তৈরি হচ্ছে কি না। শুধু hash বের করতে
    model-এর সাথে সংযোগ খোলা অর্থহীন।

    ``generator_label`` defaults to the generator the settings select, so
    the default is exactly what a live answer would carry.
    """
    label = generator_label if generator_label is not None else settings.generator_spec.label
    return cache_key(settings.retrieval_fingerprint(), label)[:16]


class AnswerGenerator:
    """Assembles context, calls the model, and validates what comes back."""

    def __init__(self, client: LLMClient, settings: Settings | None = None) -> None:
        self.client = client
        self.settings = settings or get_settings()

    def fingerprint(self) -> str:
        """Identifies the exact configuration this answer was produced under.

        Recorded on every answer and on every evaluation row, so a number
        can always be traced back to the settings that produced it.
        """
        return answer_fingerprint(self.settings, self.client.label)

    def _abstention(
        self,
        question: str,
        retrieved: list[Retrieved],
        reason: AbstainReason,
        detail: str | None,
    ) -> Answer:
        return Answer(
            question=question,
            answer=(
                "I could not find enough relevant material in the provided "
                f"documents to answer this. {detail or ''}".strip()
            ),
            citations=[],
            retrieved=retrieved,
            abstained=True,
            abstain_reason=reason,
            abstain_detail=detail,
            generator=self.client.label,
            config_fingerprint=self.fingerprint(),
        )

    def _prompts(
        self, question: str, retrieved: list[Retrieved]
    ) -> tuple[str, str, list[Retrieved]]:
        """The system prompt, the user prompt, and the passages included.

        ``included`` is not the same list as ``retrieved``: the context
        builder drops whatever does not fit the character budget. Citation
        parsing and the monetary-figure check must both run against what
        the model was actually shown, or a marker pointing at a dropped
        passage would validate and a figure quoted from one would be
        called a hallucination.

        `included` আর `retrieved` এক নয় — budget-এ যা আঁটেনি তা বাদ পড়ে।
        যাচাই করতে হয় মডেল যা দেখেছে তার বিপরীতেই।
        """
        context_block, included = build_context(retrieved, self.settings.max_context_chars)
        system = prompts.answer_system_prompt(
            org_name=self.settings.org_name,
            jurisdiction=self.settings.jurisdiction,
            max_words=self.settings.answer_max_words,
            synthetic_corpus=self.settings.synthetic_corpus_banner,
        )
        user = prompts.answer_user_prompt(question=question, context_block=context_block)
        return system, user, included

    def _validate(
        self,
        question: str,
        retrieved: list[Retrieved],
        included: list[Retrieved],
        raw: str,
        *,
        generation_ms: float,
        prompt_tokens: int,
    ) -> Answer:
        """Everything that happens between raw model output and an answer.

        One function, used by both the measured path and the streamed
        one. Two copies of these checks would eventually disagree, and the
        copy that disagreed would be the one guarding the screen a reader
        actually looks at — so the streamed answer could show a figure
        that the evaluated answer would have flagged.

        একই যাচাই দুই জায়গায় লিখলে একসময় তারা আলাদা হতো — আর যেটা আলাদা
        হতো সেটাই পাঠকের চোখের সামনের উত্তরটা পাহারা দিত।
        """
        raw = raw.strip()

        # ── Model-signalled abstention ──
        if raw.startswith(INSUFFICIENT_CONTEXT_SENTINEL):
            explanation = raw[len(INSUFFICIENT_CONTEXT_SENTINEL) :].strip(" .:—-\n")
            return Answer(
                question=question,
                answer=(explanation or "The provided documents do not cover this question."),
                citations=[],
                retrieved=retrieved,
                abstained=True,
                abstain_reason=AbstainReason.MODEL_DECLINED,
                abstain_detail=explanation or None,
                generator=self.client.label,
                generation_ms=generation_ms,
                prompt_tokens_estimated=prompt_tokens,
                config_fingerprint=self.fingerprint(),
            )

        citations = parse_citations(raw, included, strict=self.settings.strict_citation_validation)

        # ── Citation requirement ──
        if self.settings.require_at_least_one_citation and not citations:
            log.warning(
                "Answer cited nothing — treating as an abstention. "
                "Smaller models sometimes ignore the citation instruction; "
                "a lower FINAL_TOP_K or a larger model usually fixes it."
            )
            answer = self._abstention(
                question,
                retrieved,
                AbstainReason.NO_CITATIONS,
                "The model produced an answer with no source markers, so it "
                "could not be verified against the documents.",
            )
            answer.generation_ms = generation_ms
            return answer

        unsupported = unsupported_amounts(raw, included)
        if unsupported:
            # One counter per firing, not per amount: the operational
            # question is "how often does the generator produce a figure
            # the passages do not support", and an answer with three bad
            # figures is one such event, not three.
            guardrail_suppressions.labels(guardrail="monetary_figures").inc()
            log.warning(
                "Answer contains %d monetary figure(s) absent from its context: %s",
                len(unsupported),
                unsupported,
            )

        return Answer(
            question=question,
            answer=raw,
            citations=citations,
            retrieved=retrieved,
            generator=self.client.label,
            generation_ms=generation_ms,
            prompt_tokens_estimated=prompt_tokens,
            unsupported_amounts=[str(a) for a in unsupported],
            config_fingerprint=self.fingerprint(),
        )

    def generate(self, question: str, retrieved: list[Retrieved]) -> Answer:
        """Produce an answer, or a justified abstention."""
        started = time.perf_counter()

        abstain, reason, detail = should_abstain(retrieved, self.settings.min_context_score)
        if abstain and reason is not None:
            answer = self._abstention(question, retrieved, reason, detail)
            answer.total_ms = (time.perf_counter() - started) * 1000
            return answer

        system, user, included = self._prompts(question, retrieved)

        try:
            response = self.client.complete_full(user, system=system)
        except LLMError as exc:
            log.error("Generation failed: %s", exc)
            # A provider failure is reported as an abstention with a
            # distinct reason, not as a fabricated answer and not as a
            # crash. The harness counts it separately so an infrastructure
            # outage is never mistaken for the model choosing to decline.
            answer = self._abstention(question, retrieved, AbstainReason.LLM_UNAVAILABLE, str(exc))
            answer.total_ms = (time.perf_counter() - started) * 1000
            return answer

        answer = self._validate(
            question,
            retrieved,
            included,
            response.text,
            generation_ms=response.usage.latency_ms,
            prompt_tokens=response.usage.prompt_tokens,
        )
        answer.total_ms = (time.perf_counter() - started) * 1000
        return answer

    def generate_stream(
        self, question: str, retrieved: list[Retrieved]
    ) -> Generator[str, None, Answer]:
        """Yield the answer in pieces; return the validated answer.

        The generator's RETURN value is the answer — the yielded pieces
        are a draft. That split is the honest shape for this problem: a
        citation marker cannot be checked until the sentence containing it
        exists, and a monetary figure cannot be checked against the
        context until the answer is complete. Anything shown before then
        is unverified text, and in a compliance tool the unverified part
        is precisely the part a reader would act on.

        So a caller must replace what it displayed with the returned
        answer, and never treat the pieces as a result. ``/ask/stream``
        does exactly that, and sends the draft pieces only when
        ``STREAM_ANSWER_TOKENS`` is on.

        yield করা টুকরোগুলো খসড়া, আর generator যা RETURN করে সেটাই উত্তর।
        citation বা টাকার অঙ্ক পুরো উত্তর তৈরি না হওয়া পর্যন্ত যাচাই করা
        যায় না — আর compliance-এ ওই যাচাই না করা অংশটাই পাঠক কাজে লাগান।
        """
        started = time.perf_counter()

        abstain, reason, detail = should_abstain(retrieved, self.settings.min_context_score)
        if abstain and reason is not None:
            answer = self._abstention(question, retrieved, reason, detail)
            answer.total_ms = (time.perf_counter() - started) * 1000
            return answer

        system, user, included = self._prompts(question, retrieved)
        pieces: list[str] = []
        generation_started = time.perf_counter()

        try:
            for piece in self.client.stream_complete(user, system=system):
                pieces.append(piece)
                yield piece
        except LLMError as exc:
            log.error("Streamed generation failed: %s", exc)
            answer = self._abstention(question, retrieved, AbstainReason.LLM_UNAVAILABLE, str(exc))
            answer.total_ms = (time.perf_counter() - started) * 1000
            return answer

        generation_ms = (time.perf_counter() - generation_started) * 1000
        answer = self._validate(
            question,
            retrieved,
            included,
            "".join(pieces),
            generation_ms=generation_ms,
            # The streaming path does not retry, so usage is recorded by
            # the provider from its final frame rather than here.
            prompt_tokens=self.client.usage.prompt_tokens,
        )
        answer.total_ms = (time.perf_counter() - started) * 1000
        return answer
