"""Cross-encoder reranking.

The distinction that makes this architecture work
─────────────────────────────────────────────────
A **bi-encoder** — the embedding model — encodes the query and the
document *separately*, then compares two vectors. Fast enough to index
millions of passages, but the model never sees the pair together, so it
cannot reason about whether this document answers this question.

A **cross-encoder** reads the query and the document *together* in one
forward pass and scores the pair directly. Far more accurate, and far too
slow to run over a whole corpus.

Hence retrieve-then-rerank: fetch ~20 candidates cheaply with the
bi-encoder, score those 20 expensively with the cross-encoder, keep the
best 5. Cross-encoder precision at bi-encoder cost.

Why this matters more than it sounds
────────────────────────────────────
The model's context window is the scarce resource. Putting the genuinely
best 5 passages into it — rather than whichever 5 scored highest on cosine
similarity — is frequently a larger quality gain than moving to a bigger
model, and it is very much cheaper.

But the gain is bounded by recall: reranking can only reorder what
retrieval already found. If Recall@20 is 0.5, no reranker will recover the
missing half. The ablation table shows both numbers side by side for
exactly that reason.

rerank শুধু ক্রম বদলাতে পারে, নতুন কিছু খুঁজে আনতে পারে না। তাই recall কম
হলে আগে recall ঠিক করতে হবে — rerank দিয়ে সেটা সারানো যায় না।
"""

from __future__ import annotations

import math
import time
from typing import Protocol

from src.common.logging import get_logger
from src.config import Settings, get_settings
from src.constants import RERANK_SIGMOID_SCALE
from src.exceptions import ConfigurationError
from src.rag.schemas import Retrieved

log = get_logger(__name__)


class RerankerProtocol(Protocol):
    """One method, so the pipeline needs no conditional branch."""

    def rerank(self, query: str, candidates: list[Retrieved], top_k: int) -> list[Retrieved]: ...

    @property
    def model_name(self) -> str | None: ...

    @property
    def enabled(self) -> bool: ...


def normalise_logit(logit: float) -> float:
    """Map an unbounded cross-encoder logit into (0, 1) with a sigmoid.

    Required because the abstention floor (``MIN_CONTEXT_SCORE``) is
    compared against this value, and a threshold against an unbounded,
    model-specific logit is not a number anyone can reason about — "is
    -0.8 a good score?" has no answer without knowing the model.

    The logit is divided by a scale constant first. ms-marco cross-encoders
    output roughly -12…+12; a raw sigmoid over that range saturates to 0
    or 1 almost everywhere, which would make the threshold behave as a
    step function and destroy the ordering information near the boundary.

    threshold তুলনা করার জন্য score-কে 0–1 এ আনা দরকার, নইলে "0.25" মানে
    কী সেটাই বোঝা যায় না — raw logit মডেল-নির্ভর।
    """
    try:
        return 1.0 / (1.0 + math.exp(-logit / RERANK_SIGMOID_SCALE))
    except OverflowError:  # pragma: no cover - extreme logit
        return 0.0 if logit < 0 else 1.0


class CrossEncoderReranker:
    """Local cross-encoder. Free, offline, CPU-capable."""

    def __init__(self, model_name: str | None = None, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._model_name = model_name or self.settings.reranker_model
        self._model = None
        #: Resolved once, not per call: availability checking imports torch.
        self._device = self.settings.resolve_torch_device()

    @property
    def device(self) -> str:
        """The device in use, for reporting. Loads the model if needed."""
        model = self._load()
        resolved = getattr(getattr(model, "model", None), "device", None)
        return str(resolved) if resolved is not None else (self._device or "auto")

    @property
    def model_name(self) -> str | None:
        return self._model_name

    @property
    def enabled(self) -> bool:
        return True

    def _load(self):
        if self._model is not None:
            return self._model
        try:
            from sentence_transformers import CrossEncoder
        except ImportError as exc:
            raise ConfigurationError(
                "USE_RERANK=true needs sentence-transformers, which is in the "
                'optional [local] extra:\n\n    pip install -e ".[local]"\n\n'
                "Or set USE_RERANK=false — the ablation study reports what "
                "reranking is worth, so disabling it is a measurable choice "
                "rather than a loss of unknown size."
            ) from exc

        log.info(
            "Loading cross-encoder reranker: %s (device=%s)",
            self._model_name,
            self._device or "auto-detect",
        )
        self._model = CrossEncoder(self._model_name, device=self._device)
        return self._model

    def rerank(self, query: str, candidates: list[Retrieved], top_k: int) -> list[Retrieved]:
        """Score every (query, passage) pair and keep the best ``top_k``.

        Each candidate keeps its pre-rerank rank and its fusion score, so
        ``rank_movement`` can report how far reranking actually moved
        things. If that is zero everywhere, the reranker is pure latency —
        and the ablation will say so instead of leaving it to faith.
        """
        if not candidates:
            return []
        if len(candidates) == 1:
            candidates[0].rerank_score = 1.0
            candidates[0].final_rank = 1
            return candidates

        model = self._load()
        started = time.perf_counter()
        pairs = [(query, c.chunk.text) for c in candidates]
        raw_scores = model.predict(
            pairs,
            # Accelerator-aware: a GPU is idle at batch size 1, so this is
            # the cheapest speed-up on one — and the fastest way to run a
            # small card out of VRAM, which is why it is a separate knob.
            batch_size=self.settings.effective_rerank_batch_size,
            show_progress_bar=False,
        )

        for candidate, raw in zip(candidates, raw_scores, strict=True):
            logit = float(raw)
            candidate.rerank_score = (
                normalise_logit(logit) if self.settings.rerank_normalise_scores else logit
            )
            # The rerank score becomes the ranking score. The RRF value is
            # retained in `rrf_score`, so nothing is lost and the ablation
            # can still inspect what fusion thought before reranking.
            candidate.score = candidate.rerank_score

        ranked = sorted(candidates, key=lambda c: c.rerank_score or 0.0, reverse=True)
        for position, candidate in enumerate(ranked, start=1):
            candidate.final_rank = position

        log.debug(
            "Reranked %d candidates in %.0f ms",
            len(candidates),
            (time.perf_counter() - started) * 1000,
        )
        return ranked[:top_k]


class NoOpReranker:
    """Used when reranking is disabled.

    A null object rather than an ``if use_rerank:`` branch in the pipeline.
    The pipeline then has exactly one code path, which means the
    reranked and non-reranked configurations in the ablation differ only
    in the component under test — not in the surrounding control flow.

    branch না রেখে null object ব্যবহার করা হয়েছে, যাতে ablation-এ দুই
    config-এর মধ্যে শুধু পরীক্ষাধীন অংশটাই আলাদা থাকে।
    """

    @property
    def model_name(self) -> str | None:
        return None

    @property
    def enabled(self) -> bool:
        return False

    def rerank(self, query: str, candidates: list[Retrieved], top_k: int) -> list[Retrieved]:
        selected = candidates[:top_k]
        for position, candidate in enumerate(selected, start=1):
            candidate.final_rank = position
        return selected


def make_reranker(
    use_rerank: bool | None = None, settings: Settings | None = None
) -> RerankerProtocol:
    s = settings or get_settings()
    enabled = s.use_rerank if use_rerank is None else use_rerank
    return CrossEncoderReranker(settings=s) if enabled else NoOpReranker()
