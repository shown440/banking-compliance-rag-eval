"""The generated answer and its citations.

These are the shapes built from **LLM output**, which is untrusted input by
definition. A marker the model invented does not become a ``Citation``:
:mod:`src.rag.generation.validation` resolves every marker against the
passages actually retrieved and drops the ones that resolve to nothing.

এগুলো LLM-এর আউটপুট থেকে বানানো — অর্থাৎ অবিশ্বস্ত ইনপুট। মডেল নিজে
বানানো marker কখনো Citation হয় না, আগে যাচাই হয়।

``Answer.abstained`` is a typed outcome rather than an empty string,
because in a compliance setting "I cannot answer from these documents" is
a *correct* result that has to be measurable, not an error to be hidden.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, computed_field

from src.common.clock import now
from src.common.schemas.base import _Response
from src.rag.constants import AbstainReason
from src.rag.schemas import Retrieved


class Citation(BaseModel):
    """A resolved reference from an answer back to a real chunk.

    Only ever constructed from a passage that was genuinely supplied to
    the model. A marker pointing outside that set is dropped rather than
    resolved, so a fabricated citation cannot reach a user.
    """

    model_config = ConfigDict(extra="forbid")

    marker: str
    chunk_id: str
    doc_id: str
    doc_title: str
    section: str | None = None
    page: int | None = None
    quote: str = ""


class Answer(BaseModel):
    """The complete result of asking a question.

    Carries the retrieved context alongside the answer text, because an
    answer without its evidence is not auditable, and this system's whole
    claim is that its answers are auditable.
    """

    model_config = ConfigDict(extra="forbid")

    question: str
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    retrieved: list[Retrieved] = Field(default_factory=list)
    abstained: bool = False
    abstain_reason: AbstainReason | None = None
    abstain_detail: str | None = None
    #: Monetary figures present in the answer but absent from the context.
    #: Non-empty means the guardrail caught a hallucinated threshold — the
    #: most damaging error this system can make.
    unsupported_amounts: list[str] = Field(default_factory=list)
    generator: str = ""
    retrieval_ms: float = 0.0
    generation_ms: float = 0.0
    total_ms: float = 0.0
    prompt_tokens_estimated: int = 0
    cached: bool = False
    config_fingerprint: str = ""
    asked_at: datetime = Field(default_factory=now)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def citation_count(self) -> int:
        return len(self.citations)


class AskResponse(_Response):
    """The HTTP envelope around a generated answer.

    Defined here rather than beside the other RAG API schemas because its
    shape is entirely determined by ``Answer``: a single field, wrapping
    the generated result. Putting it with the request schemas would make
    the API module import the generation module and the generation module
    import the API module — a cycle created purely by filing a class in
    the tidier-looking place.

    ``Answer``-ই এর আকার ঠিক করে, তাই এখানেই থাকে — অন্যথায় দুই মডিউল
    পরস্পরকে import করত।
    """

    answer: Answer
