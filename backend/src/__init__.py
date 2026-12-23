"""ClauseLens — banking compliance RAG with a measurable evaluation harness.

Package layout, in the order a reader should follow it. One application,
one ``src/`` package, one FastAPI entry point.

    main.py        the single FastAPI entry point; the lifespan builds the
                   long-lived model clients
    config.py      every environment variable, read in exactly one place
    database.py    naming convention, declarative base, engine, sessions
    exceptions.py  the base error type and the handlers that render it

    api/v1/        the one central router; domain routers mount here

    auth/          identity: tokens, roles, password hashing, audit events
    audit/         the append-only, hash-chained audit trail
    corpus/        documents and chunks as stored entities
    rag/           extraction → chunking → retrieval → generation
    harness/       the evaluation product feature: metrics, judge,
                   statistics, ablation — API-triggered, so it lives in src
    meta/          health, configuration and branding

    llm/           the vendor-neutral model layer: client, embeddings,
                   reranker, prompts, cost. Shared, never duplicated.
    guardrails/    content-safety checks applied at defined checkpoints
    providers/     external-service boundaries (LLM vendors, vector stores)
    evaluation/    framework-neutral evaluation contracts and adapters only
    execution/     offloading blocking and CPU-heavy work
    common/        genuinely reusable, domain-agnostic code

The offline evaluation suites, datasets and reports live in the top-level
``evaluation/`` directory, outside this package: they import from here,
never the other way round.

গঠনটা এক নজরে: একটাই অ্যাপ, একটাই ``src/``, একটাই FastAPI entry point।
দামি মডেলগুলো ``llm/``-এ একবারই সংজ্ঞায়িত, ``rag/`` আর ``harness/`` সেগুলো
ব্যবহার করে — নিজের কপি বানায় না।
"""

__version__ = "1.0.0"
