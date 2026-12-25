# Architecture

**আর্কিটেকচার — কী কোথায়, আর কেন**

The design decisions and their costs are in [`adr/`](adr/). This file is
the shape of the thing.

---

## Table of contents

1. [The whole system](#1-the-whole-system)
2. [Request path](#2-request-path)
3. [Data model](#3-data-model)
4. [The retrieval pipeline](#4-the-retrieval-pipeline)
5. [The evaluation harness](#5-the-evaluation-harness)
6. [Pluggability](#6-pluggability)
7. [Security model](#7-security-model)
7a. [Observability](#7a-observability)
8. [Known limits](#8-known-limits)

---

## 1. The whole system

```
┌─────────────────────────────────────────────────────────────────────┐
│  BROWSER                                                            │
│  React 18 · JSX · Ant Design 5 · Tailwind · TanStack Query          │
│  Access token in memory only · refresh token in an HttpOnly cookie  │
└───────────────────────────┬─────────────────────────────────────────┘
                            │  HTTPS · JSON · Bearer + cookie
┌───────────────────────────▼─────────────────────────────────────────┐
│  API — FastAPI, synchronous handlers in a worker threadpool          │
│  ┌────────────────────────────────────────────────────────────────┐ │
│  │ middleware   correlation id · rate limit · metrics · headers   │ │
│  │ deps         model registry (shared) + per-request session     │ │
│  │ v1 routers   meta(/health /metrics) auth corpus query eval …   │ │
│  └────────────────────────────────────────────────────────────────┘ │
│  ┌────────────────────────────────────────────────────────────────┐ │
│  │ services     llm/ · auth · audit · cache · ingest              │ │
│  ├────────────────────────────────────────────────────────────────┤ │
│  │ rag          loader chunking embeddings store retrieval        │ │
│  │              rerank generate pipeline                          │ │
│  ├────────────────────────────────────────────────────────────────┤ │
│  │ eval         metrics stats judge golden runner ablation        │ │
│  └────────────────────────────────────────────────────────────────┘ │
└──────┬────────────────────────┬──────────────────────┬──────────────┘
       │                        │                      │
┌──────▼──────────┐   ┌─────────▼────────┐   ┌─────────▼────────────┐
│ PostgreSQL 16   │   │ Redis (optional) │   │ LLM provider          │
│ + pgvector      │   │ answers · limits │   │ ollama · gemini ·     │
│ 4 schemas       │   │ degrades to      │   │ openai · anthropic ·  │
│ 13 tables       │   │ in-process       │   │ echo                  │
└─────────────────┘   └──────────────────┘   └───────────────────────┘
```

---

## 2. Request path

The model registry is the part worth understanding.

The embedding model and the cross-encoder cost **seconds** to load and
hundreds of megabytes of memory. The pgvector store needs a **per-request**
database session. Constructing a pipeline per request is correct for the
session and catastrophic for the models.

So: the expensive, stateless components live in a process-wide registry
loaded once at startup, and each request builds a thin `RAGPipeline` around
the registry plus its own session. The pipeline object is cheap; what it
points at is not.

ব্যয়বহুল মডেল একবারই লোড হয় (startup-এ), আর প্রতি request-এ শুধু হালকা
pipeline object তৈরি হয় যেটা সেই মডেল আর request-এর session ব্যবহার করে।

```
startup   registry.warm()  → embedder + reranker + llm clients   ONCE
request   get_pipeline()   → thin object (registry + this session)  per call
shutdown  registry.cooldown() → flush the embedding cache to disk
```

---

## 3. Data model

Thirteen tables, four schemas, one database.

```
rag_core
  documents        doc_id (12-hex of the FILENAME, so it survives edits)
                   content_sha256 → unchanged files are skipped
                   is_synthetic   → drives the UI banner
  chunks           text
                   embedding     vector(384)  + HNSW index
                   text_search   tsvector GENERATED + GIN index
                   strategy      section | fixed | recursive
  ingest_runs      provenance: when the index changed, and to what

rag_eval
  golden_questions       labels, with a revision counter
  eval_runs              flattened metrics + the full config snapshot
  eval_question_results  per-question detail, with a plain-language diagnosis
  ablation_studies       findings generated from the numbers
  ablation_entries       per-configuration rows + significance tests
  answer_feedback        a reader's verdict on one answer, with the passages
                         it was given and the config fingerprint it was
                         produced under; promoted into golden_questions
                         only by a reviewer

rag_auth
  users             argon2id hash; no password column exists
  refresh_tokens    stored by jti, so logout genuinely revokes
  login_attempts    per email AND per IP

rag_audit
  audit_events      append-only, hash-chained, UNIQUE(previous_hash), no updated_at
```

**The `chunks` row is the architecture in one place.** It holds the passage,
its dense vector and its lexical index. A chunk therefore cannot be present
in one index and missing from the other — they are columns of the same row,
written by the same INSERT.

### Chunk ids are a published contract

```
1dfd4f8bf404 : s 0019
└─ doc id      │ └─ ordinal
   (filename   └─ strategy: s=section, f=fixed, r=recursive
    hash)
```

Golden labels contain these strings. The format is constructed in exactly
one place — `Chunk.build_id()` — because three near-copies is how ids start
disagreeing between code paths, and an id that disagrees with a label is an
invisible bug.

---

## 4. The retrieval pipeline

```
                    ┌──────────────────────────────────────────┐
  corpus ──────────▶│ load → chunk → embed → index + refresh   │
                    └──────────────────┬───────────────────────┘
                                       ▼
  question ──┬──▶ dense  (pgvector HNSW, cosine)   ──┐
             └──▶ sparse (BM25 | postgres_fts)     ──┤
                                                     ▼
                                          RRF: Σ 1/(k + rank)
                                                     ▼
                                  cross-encoder rerank (20 → 5)
                                                     ▼
                           abstention floor? ──yes──▶ decline
                                                     │ no
                                                     ▼
                      prompt → answer → parse [Cn] → amount guardrail
```

Each stage keeps its own verdict on every passage, so nothing downstream
has to guess what an earlier stage thought. That is what the Retrieval Lab
renders, and what lets the ablation attribute a gain to a component.

---

## 5. The evaluation harness

```
golden set ──▶ validate against the live index  ◀── the most common RAG bug
                      │
                      ▼
            ┌──────────────────────────────────┐
            │ retrieval-only      FREE          │  run this constantly
            │ full (+ judging)    costs tokens  │  run before publishing
            └──────────────┬───────────────────┘
                           ▼
    metrics (from scratch) ─┬─▶ bootstrap CI (2,000 resamples)
                            ├─▶ paired permutation test (5,000)
                            ├─▶ minimum detectable effect
                            └─▶ saturation check
                           ▼
         per-question diagnosis · persisted with its configuration
```

Two properties that most harnesses lack:

**Every metric carries an interval.** A point estimate on 42 questions is
not a result.

**A null result is distinguishable from an underpowered one.** The minimum
detectable effect says how large a difference the set *could* have
resolved, so "not significant" stops being ambiguous.

---

## 6. Pluggability

Four extension points, each a Protocol or a registry with more than one
real implementation — because an abstraction with one implementation has
not been tested as an abstraction.

| Point | Implementations | Add one by |
|---|---|---|
| `VectorStore` | pgvector · memory · chroma | A class + one line in `store/__init__.py` |
| `EmbeddingProvider` | local · openai · gemini · hash | A class + one line in `build_provider` |
| `LLMClient` | ollama · gemini · openai · anthropic · echo | ~30 lines; retries and usage are inherited |
| `SparseRetriever` | bm25 · postgres_fts | A class + one line in `make_sparse_retriever` |

---

## 7. Security model

| Concern | Measure |
|---|---|
| Password storage | Argon2id, parameters from config, transparent upgrade on login |
| Access token | 15 min, role embedded, **memory only** — never `localStorage` |
| Refresh token | HttpOnly cookie, server-side `jti` record, rotation with **reuse detection** |
| Reuse detected | The whole token family is revoked — the correct response to a leaked credential |
| Account enumeration | Uniform message **and** uniform timing (a decoy hash is verified on an unknown email) |
| Lockout | Per email and per IP, with a more generous IP limit for shared NAT |
| Authorisation | Ordered roles, enforced server-side; the frontend guard is UX only — the sidebar hides what a role cannot use and the router shows an explanation when the path is typed anyway, both from `frontend/src/config/navigation.jsx` |
| Rate limiting | Redis sliding window (sorted set + Lua, so trim-count-write is atomic), shared across replicas; degrades to a per-process window on any Redis error and reports which backend is live on `/health` |
| Uploads | Extension allow-list, content sniffed against the extension, byte ceiling counted while reading, containment re-checked after the path join, no overwrite, nothing written until every check passes |
| Audit | Append-only, hash-chained, content **and** linkage verified. Appends take a transaction advisory lock before reading the chain head, and `previous_hash` is `UNIQUE`, so concurrent writers cannot fork the trail |
| Injection | Parameterised throughout; `websearch_to_tsquery` for the lexical path |
| Path traversal | Ingest paths are containment-checked against `CORPUS_DIR` |
| Malformed `X-Forwarded-For` | Validated as an IP, else discarded — it reaches an `inet` column and is attacker-controlled |
| Secrets in logs | The formatter redacts secret-shaped keys and values |
| Production boot | Refuses to start on placeholder credentials or with `/docs` public |

---

## 7a. Observability

**Metrics.** `GET /api/v1/metrics` serves Prometheus exposition from a
**private** registry — the process-global default would publish whatever
any dependency decides to export. Four families: HTTP request count and
duration labelled by route *template*, per-stage RAG latency (retrieve,
rerank, generate), ask outcomes, and guardrail suppressions. Counters are
incremented in the **service**, not the route, so the CLI and the harness
are counted on the same path as the API.

The label set is closed by design and by test: no question text, no user
identity, no document id, and an unmatched URL collapses to `unmatched`,
so a scanner cannot grow the series count. In production the settings
validator refuses to boot when the endpoint is enabled without
`METRICS_TOKEN`.

**Tracing.** OpenTelemetry sits behind an optional `otel` extra and is
off by default. The SDK is imported inside the configure function: if it
is absent the service logs a warning and runs untraced, because an
optional dependency must never be able to take the API down.

**Dashboards.** `make observability-up` starts Prometheus and Grafana
behind a compose profile, with the data source and an eight-panel
dashboard provisioned read-only from
[../infra/observability/](../infra/observability/).

**বাংলা।** metric আলাদা private registry-তে, label-এ কখনো প্রশ্ন, ব্যবহারকারী
বা ডকুমেন্ট id যায় না; tracing ঐচ্ছিক ও default-এ বন্ধ; dashboard compose
profile-এর পিছনে।

---

## 8. Known limits

Stated here because these are the questions a reviewer should ask.

| Limit | Detail |
|---|---|
| **The benchmark is underpowered, no longer saturated** | The rebuilt corpus (18 documents, 155 questions) dropped the dense-only baseline to Recall@1 0.682 and one ablation comparison now clears significance (p=0.0062). Reranking and BM25 fusion move the metrics by about 0.02 against a minimum detectable effect of 0.044–0.057, so they remain unresolved. The harness reports this itself. |
| **The corpus is synthetic** | Published metrics describe fabricated text, not real regulation. |
| **BM25 is rebuilt in memory** | Fine for thousands of chunks, wrong for millions. `postgres_fts` is the path that scales. |
| **Streaming shows stages, not unvalidated prose, by default** | Nothing in an answer is validated until it is complete, so `STREAM_ANSWER_TOKENS` is off and only stages and passages stream. A proxy in front of `/ask/stream` needs a read timeout above `LLM_TIMEOUT_SECONDS`: the handlers are synchronous (ADR 0004), so generation is one silent span and there is no heartbeat. |
| **Faithfulness is LLM-judged** | A relative signal, not truth. The exact metrics carry the weight. |
| **The threadpool bounds concurrency** | Generation holds a thread for seconds; a job queue is the right answer at scale. Measured: retrieval throughput saturates near **17 req/s**, and past ten concurrent callers latency grows with no gain in capacity (`make loadtest`). |
| **Audit is tamper-evident, not tamper-proof** | Database write access could recompute the chain. |
| **Embedding dimension is fixed at migration time** | Changing the model needs `make reindex`, not a config edit. |
