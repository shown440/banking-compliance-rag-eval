"""Rewriting a question before it is embedded.

Two strategies, and the difference between them is the point of measuring
both:

``expand`` — **free and deterministic.**
    Appends the vocabulary that regulatory drafting actually uses around
    a concept. A user asks "how long do we keep records?"; the documents
    say "shall be retained for ten years from the date the relationship
    ends". No model is involved, so it costs nothing, it is reproducible,
    and it can be unit tested exactly.

``hyde`` — **a model call per query.**
    Hypothetical Document Embeddings: ask the generator to write the
    passage that WOULD answer the question, then retrieve with that text
    instead of the question. The premise is that a hypothetical answer
    sits closer in embedding space to a real answer than a question does,
    because questions and answers are different registers.

Why both are configurations rather than defaults
────────────────────────────────────────────────
HyDE adds a full generation to every query — on this stack, seconds — and
it can *hurt*: a hallucinated hypothetical that invents a figure pulls
retrieval toward passages containing that invented figure. On regulatory
text, where the exact circular number is the discriminating token, a
fluent hypothetical can easily be worse than the user's own precise
words. That is an empirical question, so it is answered empirically: both
appear in the ablation study with a p-value, and neither ships on by
default.

HyDE প্রতিটা প্রশ্নে একটা পূর্ণ generation যোগ করে — কয়েক সেকেন্ড। আর
ক্ষতিও করতে পারে: কাল্পনিক উত্তরে যদি ভুল অঙ্ক আসে, retrieval সেই ভুল
অঙ্কের দিকেই টানে। তাই দুটোই ablation-এ মাপা হয়, কোনোটাই default নয়।

The rewritten text is always returned alongside the original, never in
place of it: an audit trail that records a question the user did not ask
is not an audit trail.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Protocol

from src.common.logging import get_logger

log = get_logger(__name__)

#: Concept → the words regulatory text uses for it. Deliberately small
#: and specific: a large synonym list dilutes the query and costs recall,
#: which is the failure mode of naive expansion. Every entry here appears
#: verbatim in the corpus.
#:
#: ছোট আর নির্দিষ্ট রাখা হয়েছে — বড় synonym তালিকা query-কে পাতলা করে দেয়
#: আর recall কমায়।
_TERM_EXPANSIONS: dict[str, tuple[str, ...]] = {
    "keep": ("retained", "retention period"),
    "store": ("retained", "retention period"),
    "how long": ("retained", "retention period"),
    "limit": ("threshold", "shall not exceed"),
    "maximum": ("threshold", "shall not exceed"),
    "cap": ("threshold", "shall not exceed"),
    "deadline": ("within", "working days", "shall be submitted"),
    "when": ("within", "working days"),
    "fine": ("penalty", "attracts a penalty"),
    "punishment": ("penalty", "attracts a penalty"),
    "report": ("reporting", "shall report"),
    "customer check": ("customer due diligence", "verification"),
    "kyc": ("customer due diligence", "identification"),
    "owner": ("beneficial owner", "beneficial ownership"),
    "pep": ("politically exposed person",),
    "sanction": ("designated person", "freeze"),
    "approve": ("approval", "senior management approval"),
}

#: The instruction for HyDE. Short on purpose: a long prompt produces a
#: long hypothetical, and a long hypothetical drifts away from the
#: question it was supposed to represent.
_HYDE_PROMPT = (
    "Write one short paragraph, in the style of a banking regulatory "
    "circular, that would directly answer the question below. Write it as "
    "a provision, not as an answer to a person. Do not say you are "
    "uncertain and do not refuse. If a figure is needed, write the figure "
    "in the usual form (for example 'BDT 10,00,000').\n\n"
    "Question: {question}\n\nProvision:"
)


class _Client(Protocol):
    """The slice of an LLM client this module needs."""

    def complete(self, prompt: str, *, max_tokens: int | None = ...) -> str: ...


@dataclass
class RewrittenQuery:
    """What retrieval will use, and what the user actually asked.

    Both are carried because the audit trail records the question as
    asked, while the retrieval provenance has to explain what was
    searched for. Collapsing them would make one of those two records
    wrong.
    """

    original: str
    #: The text that is embedded and searched with.
    text: str
    strategy: str
    #: Terms added by ``expand``; empty for the other strategies.
    added_terms: tuple[str, ...] = ()
    #: True when a model call was made, so cost accounting can see it.
    used_model: bool = False
    notes: list[str] = field(default_factory=list)

    @property
    def changed(self) -> bool:
        return self.text.strip() != self.original.strip()


def expand_regulatory_terms(question: str) -> RewrittenQuery:
    """Append the drafting vocabulary a question implies. Free, exact.

    Matching is on whole words so "limit" does not fire on "limited" and
    "when" does not fire inside "whenever" — the kind of substring match
    that quietly adds noise to every query.
    """
    lowered = question.lower()
    added: list[str] = []
    for concept, expansions in _TERM_EXPANSIONS.items():
        pattern = r"\b" + re.escape(concept) + r"\b"
        if re.search(pattern, lowered):
            added.extend(term for term in expansions if term.lower() not in lowered)

    # De-duplicate while keeping the order, so the result is stable and
    # the test can assert on it. dict.fromkeys preserves insertion order
    # and says what it does, unlike a set-side-effect comprehension.
    unique = list(dict.fromkeys(added))

    if not unique:
        return RewrittenQuery(original=question, text=question, strategy="expand")

    return RewrittenQuery(
        original=question,
        text=f"{question} {' '.join(unique)}",
        strategy="expand",
        added_terms=tuple(unique),
    )


class QueryRewriter:
    """Applies the configured strategy, and degrades to the question.

    A rewriting stage that can fail the query is worse than no rewriting
    stage: the user asked something answerable and got an error from an
    optional optimisation. Every failure path here returns the original
    question with a note saying why.
    """

    #: Strategies this class accepts. ``none`` is the default everywhere.
    STRATEGIES = ("none", "expand", "hyde")

    def __init__(
        self,
        strategy: str = "none",
        *,
        client: _Client | None = None,
        max_tokens: int = 160,
    ) -> None:
        if strategy not in self.STRATEGIES:
            raise ValueError(
                f"Unknown query rewrite strategy {strategy!r}. "
                f"Expected one of {', '.join(self.STRATEGIES)}."
            )
        self.strategy = strategy
        self._client = client
        self._max_tokens = max_tokens

    def rewrite(self, question: str) -> RewrittenQuery:
        if self.strategy == "none":
            return RewrittenQuery(original=question, text=question, strategy="none")
        if self.strategy == "expand":
            return expand_regulatory_terms(question)
        return self._hyde(question)

    def _hyde(self, question: str) -> RewrittenQuery:
        if self._client is None:
            # Configured for HyDE with no generator available. Retrieval
            # still works; it simply uses the question, and the note says
            # the configuration was not honoured rather than letting a
            # silent fallback be read as a measured HyDE result.
            return RewrittenQuery(
                original=question,
                text=question,
                strategy="hyde",
                notes=["No LLM client available — HyDE skipped, question used as-is."],
            )

        try:
            hypothetical = self._client.complete(
                _HYDE_PROMPT.format(question=question), max_tokens=self._max_tokens
            ).strip()
        except Exception as exc:
            log.warning("HyDE generation failed (%s) — using the question as-is", exc)
            return RewrittenQuery(
                original=question,
                text=question,
                strategy="hyde",
                used_model=True,
                notes=[f"HyDE generation failed: {exc}"],
            )

        if len(hypothetical) < 40:
            # A one-line refusal or an empty completion is not a
            # hypothetical passage. Embedding it would move the query
            # somewhere arbitrary.
            return RewrittenQuery(
                original=question,
                text=question,
                strategy="hyde",
                used_model=True,
                notes=[f"HyDE produced {len(hypothetical)} characters — too short to use."],
            )

        # The question is KEPT alongside the hypothetical rather than
        # replaced by it. The hypothetical supplies the register of an
        # answer; the question supplies the exact tokens — a circular
        # number, a defined term — that a fluent hypothetical may have
        # paraphrased away. On regulatory text those tokens are the
        # discriminating signal, and dropping them is how HyDE loses
        # recall on precisely the questions that matter most.
        #
        # প্রশ্নটাও রাখা হয় — কারণ circular নম্বরের মতো শব্দগুলোই আসল
        # পার্থক্য তৈরি করে, আর কাল্পনিক অনুচ্ছেদ সেগুলো হারিয়ে ফেলতে পারে।
        return RewrittenQuery(
            original=question,
            text=f"{question}\n\n{hypothetical}",
            strategy="hyde",
            used_model=True,
        )
