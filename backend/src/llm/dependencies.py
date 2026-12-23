"""Accessors for the models created once at startup.

The embedder and the cross-encoder reranker cost seconds to construct and
hundreds of megabytes to hold. Building either per request would make the
first request of every worker slow and the memory footprint unbounded, so
they are constructed once — in the application lifespan, or on first use
for the CLI — and handed out from here.

মডেলগুলো একবারই তৈরি হয়, startup-এ। প্রতি request-এ বানালে প্রথম request
সেকেন্ডের পর সেকেন্ড নিত, আর মেমোরি বেড়েই যেত।

This is the "long-lived clients" accessor the structure rules require: the
registry owns the objects, and every consumer asks here rather than
constructing its own copy.
"""

from __future__ import annotations

from src.common.logging import get_logger
from src.config import Settings
from src.llm.client import LLMClient
from src.llm.embeddings import Embedder
from src.llm.model_loader import build_generator, build_judge
from src.llm.reranker import RerankerProtocol, make_reranker

log = get_logger(__name__)


class ModelRegistry:
    """Process-wide holder for everything expensive to construct.

    Populated by the application lifespan at startup, so the first user
    request does not pay a ninety-second model load. Every member is
    stateless with respect to a request, which is what makes sharing them
    across requests safe.
    """

    def __init__(self) -> None:
        self.embedder: Embedder | None = None
        self.reranker: RerankerProtocol | None = None
        self.generator_client: LLMClient | None = None
        self.judge_client: LLMClient | None = None
        self._warm = False

    def warm(self, settings: Settings) -> None:
        """Load models. Called once, at startup."""
        if self._warm:
            return

        log.info("Warming models — this is the slow part of startup")
        self.embedder = Embedder(settings=settings)
        # Touching `.dim` forces the model to load now rather than on the
        # first request, and verifies it against EMBEDDING_DIM before any
        # traffic arrives.
        self.embedder.verify_dimension()
        log.info("Embedder ready: %s (%d dimensions)", self.embedder.model_name, self.embedder.dim)

        self.reranker = make_reranker(settings=settings)
        if self.reranker.enabled:
            log.info("Reranker ready: %s", self.reranker.model_name)

        if settings.llm_enabled:
            self.generator_client = build_generator(settings)
            reachable, detail = self.generator_client.health()
            log.info(
                "Generator: %s (%s)",
                self.generator_client.label,
                "reachable" if reachable else f"UNREACHABLE — {detail}",
            )
            if settings.judge_enabled:
                self.judge_client = build_judge(settings)

        self._warm = True

    def cooldown(self) -> None:
        """Flush the embedding cache on shutdown so it survives a restart."""
        if self.embedder is not None:
            self.embedder.save_cache()


#: The single registry instance, populated by the lifespan handler.
registry = ModelRegistry()
