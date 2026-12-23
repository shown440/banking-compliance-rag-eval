"""Building the retrieval pipeline for one request.

The expensive parts — the embedder and the reranker — come from
:mod:`src.llm.dependencies`, which holds them for the process. What is
built here per request is only the thin pipeline wrapper around those
shared models plus this request's database session.

দামি অংশ (embedder, reranker) process-এ একবার; এখানে প্রতি request-এ শুধু
পাতলা pipeline-টা বানানো হয়।
"""

from __future__ import annotations

from collections.abc import Generator
from typing import Annotated

from fastapi import Depends

from src.common.dependencies import DbDep, SettingsDep
from src.common.logging import get_logger
from src.llm.dependencies import registry
from src.providers.vector_store import make_store
from src.rag.generation.service import AnswerGenerator
from src.rag.service import RAGPipeline

log = get_logger(__name__)


# ── Pipeline ──────────────────────────────────────────────────────────


def get_pipeline(
    db: DbDep,
    settings: SettingsDep,
) -> Generator[RAGPipeline, None, None]:
    """A pipeline scoped to this request's session.

    The store is built around the request's session, so everything the
    pipeline reads and writes is inside the caller's transaction. The
    models come from the registry and are shared.
    """
    store = make_store(settings.vector_store, session=db)
    generator = None
    if registry.generator_client is not None:
        generator = AnswerGenerator(registry.generator_client, settings)

    pipeline = RAGPipeline(
        store,
        embedder=registry.embedder,
        reranker=registry.reranker,
        generator=generator,
        enable_generation=generator is not None,
        settings=settings,
    )
    yield pipeline


PipelineDep = Annotated[RAGPipeline, Depends(get_pipeline)]
