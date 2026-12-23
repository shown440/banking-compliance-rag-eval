"""Framework-neutral evaluation contracts.

Nothing here imports DeepEval, Ragas or any other evaluation framework.
That is the entire point of the module: the application records what
happened during a query — the question, the contexts retrieved, the answer
produced, the citations resolved — and an adapter translates that into
whichever framework a suite happens to use.

এখানে কোনো evaluation framework import করা হয় না — অ্যাপ শুধু কী ঘটল সেটা
লিখে রাখে, আর adapter সেটাকে যেকোনো framework-এর ভাষায় অনুবাদ করে।

Why the indirection is worth one small module: a framework is a
dependency with its own release cadence, its own transitive tree and its
own opinions about what a "test case" is. Letting it reach into the
request path would make an upgrade of that framework a change to the
application. Here, it is a change to one adapter.

Three shapes cover everything this project evaluates:

``EvaluationSample``   one question, what was retrieved, what was answered
``RetrievedContext``   one passage, with the provenance that made it rank
``EvaluationResult``   one metric's verdict on one sample
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from src.common.clock import now

#: What a metric produces. A judged metric returns a score with a reason;
#: a deterministic one returns a score and nothing to explain.
ResultKind = Literal["deterministic", "judged"]


class RetrievedContext(BaseModel):
    """One passage as the pipeline saw it, with why it ranked where it did.

    The provenance fields are not decoration. A retrieval failure has three
    distinct shapes — never retrieved, retrieved but ranked badly,
    retrieved well but ignored — and they have three different fixes. A
    context record that kept only the text could not tell them apart.
    """

    model_config = ConfigDict(frozen=True)

    chunk_id: str
    text: str
    doc_id: str = ""
    doc_title: str = ""
    section: str | None = None
    page: int | None = None

    final_rank: int | None = None
    dense_rank: int | None = None
    sparse_rank: int | None = None
    rerank_score: float | None = None


class EvaluationSample(BaseModel):
    """Everything one evaluated interaction consisted of.

    ``expected_chunk_ids`` is what a human labelled; ``retrieved`` is what
    the system actually produced. Every retrieval metric is a comparison
    between those two lists, which is why both live on the same object
    rather than being joined later by id.
    """

    model_config = ConfigDict(frozen=True)

    question_id: str
    question: str

    #: Human-labelled ground truth. Empty for an abstention question,
    #: where the correct behaviour is to retrieve nothing usable.
    expected_chunk_ids: tuple[str, ...] = ()
    expected_answer: str | None = None

    retrieved: tuple[RetrievedContext, ...] = ()
    answer: str | None = None
    citations: tuple[str, ...] = ()

    abstained: bool = False
    abstain_reason: str | None = None

    #: The configuration that produced this sample. Two samples with
    #: different fingerprints are not comparable, and the harness refuses
    #: to pool them.
    config_fingerprint: str = ""
    captured_at: datetime = Field(default_factory=now)


class EvaluationResult(BaseModel):
    """One metric's verdict on one sample."""

    model_config = ConfigDict(frozen=True)

    metric_key: str
    question_id: str
    score: float
    kind: ResultKind = "deterministic"

    #: Whether the score cleared the configured threshold. ``None`` when no
    #: threshold applies, which is deliberately different from "failed".
    passed: bool | None = None

    #: A judge's stated reason. Always empty for a deterministic metric —
    #: there is nothing to explain about an exact set comparison.
    reason: str = ""

    #: Set when the score came from a model, so a reader can tell whether
    #: the judge was independent of the generator.
    judge_model: str = ""
    judge_is_independent: bool | None = None

    details: dict[str, Any] = Field(default_factory=dict)
