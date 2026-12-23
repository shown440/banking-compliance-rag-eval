"""Shared fixtures.

The whole unit suite runs with **no database, no model download and no
network**. Two substitutions make that possible, and both are real,
selectable providers rather than test doubles:

``EMBEDDING_PROVIDER=hash``  a deterministic pseudo-embedder. Exercises
                             the fusion, reranking and metric code paths
                             without 2 GB of torch.
``LLM_PROVIDER=echo``        a stub that assembles its answer from the
                             supplied passages with correct citation
                             markers, and invents nothing.

That matters beyond convenience: CI stays fast and deterministic, and a
reviewer who clones the repository can run the suite before deciding
whether to install anything heavy.

পুরো unit suite DB, model download বা network ছাড়াই চলে — তাই CI দ্রুত আর
নির্দিষ্ট, আর যে কেউ clone করে সাথে সাথেই টেস্ট চালাতে পারে।
"""

from __future__ import annotations

import os

import pytest

# Set BEFORE src is imported anywhere: src.config reads the
# environment at import time and caches the result, so an override applied
# after the first import would be silently ignored.
os.environ.setdefault("EMBEDDING_PROVIDER", "hash")
os.environ.setdefault("LLM_PROVIDER", "echo")
os.environ.setdefault("JUDGE_PROVIDER", "echo")
os.environ.setdefault("JUDGE_MODEL", "")
os.environ.setdefault("USE_RERANK", "false")
os.environ.setdefault("REDIS_ENABLED", "false")
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("JWT_SECRET_KEY", "test-only-secret-not-used-in-any-deployment")
os.environ.setdefault("EVAL_BOOTSTRAP_SAMPLES", "200")
os.environ.setdefault("EVAL_PERMUTATION_SAMPLES", "500")


@pytest.fixture(autouse=True)
def _reset_settings_cache():
    """Clear the settings cache between tests.

    ``get_settings`` is ``lru_cache``d so one process has one view of
    configuration. A test that overrides an environment variable would
    otherwise leak that override into every test that follows it.
    """
    from src.common.rate_limit import reset_rate_limiter
    from src.config import get_settings

    get_settings.cache_clear()
    # The limiter is built from settings and then cached, so it has to be
    # dropped with them. A limiter left over from a test that set a limit
    # of 1 would reject the next test's first request.
    reset_rate_limiter()
    yield
    get_settings.cache_clear()
    reset_rate_limiter()


@pytest.fixture
def settings():
    from src.config import get_settings

    return get_settings()


@pytest.fixture
def embedder():
    """Deterministic embedder. No model, no download."""
    from src.llm.embeddings import Embedder, HashEmbeddingProvider

    return Embedder(provider=HashEmbeddingProvider(384), use_cache=False)


@pytest.fixture
def document():
    """A small document with detectable section structure."""
    from src.rag.schemas import Document

    text = """# Test Guidelines

## 1. Definitions

### 1.1 Reporting entity

"Reporting entity" means a bank or financial institution.

### 1.2 Structuring

"Structuring" means dividing a transaction to stay below a threshold.

## 2. Reporting Obligations

### 2.1 Cash transactions

A reporting entity shall report any cash transaction of BDT 10,00,000 or
above, within 21 days of the end of the month.

### 2.2 Suspicious transactions

A report shall be filed within 30 days of the suspicion arising.

## 3. Record Retention

Records shall be retained for five years.
"""
    return Document(
        doc_id="abcdef123456",
        source_path="test.md",
        title="Test Guidelines",
        text=text,
        content_sha256="deadbeef",
    )


@pytest.fixture
def chunks(document):
    from src.rag.semantic.chunks import chunk_corpus

    return chunk_corpus([document], "section")


@pytest.fixture
def store(chunks, embedder):
    """An in-memory store, populated."""
    from src.providers.vector_store import make_store

    store = make_store("memory")
    store.add(chunks, embedder.encode([c.text for c in chunks]))
    return store


@pytest.fixture
def pipeline(store, embedder, settings):
    from src.rag.service import RAGPipeline

    return RAGPipeline(
        store,
        embedder=embedder,
        use_hybrid=True,
        use_rerank=False,
        enable_generation=True,
        settings=settings,
    )
