# Code navigation — where everything is, and why

**কোথায় কী কোড আছে, আর কেন সেখানে — ধাপে ধাপে**

This is the map. Read it top to bottom once and you will know where to
change anything. Every path is clickable, and the **Why there** column is
the part that matters — a file in the wrong layer is a file that will be
imported by something that should not know about it.

এটা পুরো কোডের ম্যাপ। একবার উপর থেকে নিচে পড়লেই বুঝবেন কোন জিনিস কোথায়
বদলাতে হবে। "কেন সেখানে" কলামটাই আসল — ভুল স্তরে রাখা ফাইল এমন কিছু
দিয়ে import হয়ে যায়, যার সেটা জানারই দরকার ছিল না।

---

## Table of contents

1. [The 60-second tour](#1-the-60-second-tour--৬০-সেকেন্ডে-পুরো-সিস্টেম)
2. [Layer map and the one-way rule](#2-layer-map-and-the-one-way-rule--স্তরবিন্যাস)
3. [Where every calculation lives](#3-where-every-calculation-lives--সব-হিসাব-কোথায়)
4. [Follow one question through the system](#4-follow-one-question-through-the-system--একটা-প্রশ্ন-কীভাবে-উত্তর-হয়)
5. [Follow one ingestion](#5-follow-one-ingestion--corpus-কীভাবে-index-হয়)
6. [Follow one evaluation](#6-follow-one-evaluation--eval-কীভাবে-চলে)
7. [Frontend map](#7-frontend-map--frontend-কোথায়-কী)
8. [Common changes, and the exact file](#8-common-changes-and-the-exact-file--কী-বদলাতে-কোন-ফাইল)
9. [Where the configuration lives](#9-where-the-configuration-lives--কনফিগ-কোথায়)

---

## 1. The 60-second tour — ৬০ সেকেন্ডে পুরো সিস্টেম

```
                      ┌──────────────────────────────────────────┐
  data/corpus/  ─────▶│ loader → chunking → embeddings → store   │  INGEST
                      └──────────────────┬───────────────────────┘
                                         ▼
      ┌──────────────────────────────────────────────────────────┐
  Q ─▶│ retrieval:  dense ──┐                                    │  QUERY
      │             sparse ─┴─▶ RRF fusion ─▶ rerank ─▶ generate │
      └──────────────────────────┬───────────────────────────────┘
                                 ▼
      ┌──────────────────────────────────────────────────────────┐
      │ eval:  metrics · judge · stats · ablation                │  MEASURE
      └──────────────────────────────────────────────────────────┘
```

**Four directories carry almost all the meaning:**

| Read this first | What it is |
|---|---|
| [backend/.env.example](../backend/.env.example) | The configuration contract. 187 variables, each explained in place. Start here. |
| [backend/src/rag/](../backend/src/rag/) | The pipeline. Eight files, in pipeline order. |
| [backend/src/harness/](../backend/src/harness/) | The evaluation harness. **This is the point of the project.** |
| [docs/adr/](adr/) | Seven decisions, each with what it costs. |

---

## 2. Layer map and the one-way rule — স্তরবিন্যাস

Dependencies point **downward only**. `core` imports nothing from the
layers above it; `api` imports from everything below. That rule is what
keeps the graph acyclic and every module testable on its own.

নির্ভরতা শুধু নিচের দিকে যায়। `core` উপরের কোনো স্তর থেকে কিছু import
করে না। এই নিয়মই প্রতিটা module আলাদাভাবে টেস্ট করা সম্ভব করে।

```
api/          ← HTTP. Thin: validate, delegate, serialise.
  ↓
services/     ← LLM providers, auth, audit, cache, ingest orchestration
  ↓
eval/   rag/  ← The harness, and the pipeline
  ↓
db/           ← SQLAlchemy models and the session factory
  ↓
domain/       ← Pydantic contracts: the vocabulary every layer speaks
  ↓
core/         ← config, errors, logging, hashing, security, money
```

| Directory | Files | Why there |
|---|---|---|
| [config.py](../backend/src/config.py) · [database.py](../backend/src/database.py) · [exceptions.py](../backend/src/exceptions.py) · [middleware.py](../backend/src/middleware.py) · [main.py](../backend/src/main.py) · [cli.py](../backend/src/cli.py) | the six top-level modules | Flat on purpose: a one-of-a-kind module in a directory of one is a directory that lies about having siblings. `config.py` is the only module that reads `os.environ`. |
| [common/](../backend/src/common/) | `money` `clock` `hashing` `logging` `metrics` `tracing` `security/` `schemas/base.py` `dependencies` | Imports nothing from above. `schemas/base.py` holds `_Request` (`extra="forbid"`) and `_Response`, which every DTO inherits. |
| [auth/](../backend/src/auth/) | `router` `schemas` `models` `security` `tokens` `dependencies` `constants` | Passwords in `security.py`, JWTs in `tokens.py` — separated because they fail differently. The `Require*` guards live in `dependencies.py` and are reused, never re-implemented in a handler. |
| [rag/](../backend/src/rag/) | `extraction` `semantic/chunks` `retrieval/` `generation/` `ingestion` `service` `routes` `schemas` | Named in pipeline order. Read them in that order. `retrieval/` and `generation/` are packages because each holds several independently testable steps. |
| [harness/](../backend/src/harness/) | `metrics` `stats` `judge` `golden` `runner` `ablation` `router` | Evaluation **as a product feature** — it is reachable over HTTP. Every metric implemented from scratch, so each number can be explained line by line. |
| [evaluation/](../backend/src/evaluation/) | `schemas` `registry` `adapters/` | Contracts only, no framework imports at module scope. The offline suites in the top-level [evaluation/](../evaluation/) import `src/`; nothing imports them back. |
| [guardrails/](../backend/src/guardrails/) | `validators/` | Input and output checks. [monetary_figures.py](../backend/src/guardrails/validators/monetary_figures.py) is the one whose target is 0.000 and a CI gate. |
| [llm/](../backend/src/llm/) | `embeddings` `reranker` `client` `cost` `cache` `model_loader` `prompts/` `dependencies` | The model layer the RAG feature consumes. Prompts are files, not string literals buried in a service. |
| [providers/](../backend/src/providers/) | `llm/` (ollama · cloud · echo) · `vector_store/` (pgvector · chroma · memory) | Anything with a swappable implementation behind one Protocol. |
| [audit/](../backend/src/audit/) | `chain` `service` `router` `models` | [chain.py](../backend/src/audit/chain.py) is the hash chain. Verification checks content **and** linkage. |
| [corpus/](../backend/src/corpus/) · [meta/](../backend/src/meta/) · [execution/](../backend/src/execution/) | each a router plus its schemas; `execution/` holds the thread-offload helpers | Small domains stay small. `execution/` exists because the expensive work here is CPU-bound — see [ADR 0004](adr/0004-synchronous-sqlalchemy.md). |
| [api/v1/router.py](../backend/src/api/v1/router.py) | the one mount point | Every domain router is included here and nowhere else. One file answers "what endpoints exist". |

---

## 3. Where every calculation lives — সব হিসাব কোথায়

This is the table to bookmark. **Every number this system reports is
computed in exactly one place.**

প্রতিটা সংখ্যা ঠিক একটা জায়গাতেই হিসাব হয়। দুই জায়গায় হিসাব করলে একদিন
দুটো আলাদা উত্তর আসবে, আর কোনটা ঠিক বোঝা যাবে না।

| Calculation | File | Function | Note |
|---|---|---|---|
| **Recall@k** | [harness/metrics.py](../backend/src/harness/metrics.py) | `recall_at_k` | The ceiling on answer quality |
| **Precision@k** | eval/metrics.py | `precision_at_k` | Denominator is results *returned*, not `k` |
| **MRR** | eval/metrics.py | `reciprocal_rank` | `1 / rank` of the first hit |
| **nDCG@k** | eval/metrics.py | `ndcg_at_k`, `dcg_at_k` | Tested against `1/log₂3` to 9 s.f. |
| **Bootstrap CI** | [harness/stats.py](../backend/src/harness/stats.py) | `bootstrap_interval` | 2,000 resamples, fixed seed |
| **p-value** | eval/stats.py | `paired_permutation_test` | Paired; `(count+1)/(N+1)` |
| **Cohen's d** | eval/stats.py | `cohens_d_paired` | "Significant but tiny" made visible |
| **Minimum detectable effect** | eval/stats.py | `minimum_detectable_effect` | Separates *no effect* from *not enough data* |
| **Saturation** | eval/stats.py | `is_saturated` | Why the ablation table is flat |
| **RRF fusion** | [rag/retrieval/](../backend/src/rag/retrieval/) | `reciprocal_rank_fusion` | `Σ 1/(k + rank)` |
| **MMR** | rag/retrieval.py | `HybridRetriever.mmr` | `λ·rel − (1−λ)·max_sim` |
| **Cosine similarity** | [providers/vector_store/memory.py](../backend/src/providers/vector_store/memory.py) | `search_dense` | A dot product — vectors are L2-normalised |
| **Rerank normalisation** | [llm/reranker.py](../backend/src/llm/reranker.py) | `normalise_logit` | Sigmoid; the abstention floor compares against *this* |
| **Faithfulness** | [harness/judge.py](../backend/src/harness/judge.py) | `score_faithfulness` | LLM-as-judge; median of N samples |
| **Coverage** | eval/judge.py | `score_coverage` | Substring; digits compared separator-stripped |
| **Citation accuracy** | eval/judge.py | `score_citation_accuracy` | **Exact** set membership |
| **Abstention rates** | eval/judge.py | `aggregate_answers` | Both correct *and* over-abstention |
| **Hallucinated figures** | [guardrails/validators/monetary_figures.py](../backend/src/guardrails/validators/monetary_figures.py) | `unsupported_amounts` | Compared as `Decimal`, so formatting cannot defeat it |
| **Monetary parsing** | [common/money.py](../backend/src/common/money.py) | `extract_amounts`, `to_decimal` | `Decimal` only; a `float` argument is **rejected** |
| **Lakh/crore grouping** | core/money.py · [frontend utils/currency.js](../frontend/src/utils/currency.js) | `format_amount`, `groupLakhCrore` | Display only; no browser arithmetic |
| **Audit hash chain** | [audit/chain.py](../backend/src/audit/chain.py) | `chain_hash`, `verify_chain` | Verifier checks content **and** linkage |
| **Config fingerprint** | [config.py](../backend/src/config.py) | `retrieval_fingerprint` | Hashed into the cache key and every eval row |
| **Cost projection** | [llm/cost.py](../backend/src/llm/cost.py) | `estimate_run`, `enforce_guard` | Runs **before** the first billable call |
| **Accelerator resolution** | [config.py](../backend/src/config.py) | `resolve_torch_device`, `ollama_compute_options` | Probes availability; degrades to CPU with a warning rather than crashing |
| **Rerank batch size** | core/config.py | `effective_rerank_batch_size` | `TORCH_RERANK_BATCH_SIZE` overrides `RERANKER_BATCH_SIZE` |
| **Answer fingerprint** | [rag/generation/service.py](../backend/src/rag/generation/service.py) | `answer_fingerprint` | Recorded on every answer; the feedback queue compares against it to flag a complaint nobody can reproduce |
| **Rate-limit window** | [common/rate_limit.py](../backend/src/common/rate_limit.py) | `RedisWindow.hit`, `InProcessWindow.hit` | One sliding window per `(subject, limit, window, path)`; the Redis path is a Lua script so trim-count-write is atomic |
| **Chart palette checks** | [frontend/scripts/validate_palette.js](../frontend/scripts/validate_palette.js) | `validate`, `deltaE`, `simulate` | OKLab, no dependencies; six checks, non-zero exit — `make check-palette` — ছয়টা যাচাই, CI-তেও চলে |
| **Status-tag contrast** | [components/StatusTag](../frontend/src/components/StatusTag/StatusTag.jsx) · [index.css](../frontend/src/index.css) | `StatusTag`, `--tag-*` variables | Every status tag in the app; each pair measured at 8:1 or better, light and dark — antd-এর preset tag ছিল 3.37:1 |
| **Keyboard access to wide tables** | [hooks/useFocusableScrollRegions.js](../frontend/src/hooks/useFocusableScrollRegions.js) | `useFocusableScrollRegions` | antd leaves its scroll container unfocusable; this adds the tab stop, nothing visual |
| **Cache round trip** | [common/schemas/base.py](../backend/src/common/schemas/base.py) · [llm/cache.py](../backend/src/llm/cache.py) | `cacheable_dump`, `AnswerCache.get_model` | Computed fields are stripped before writing and recomputed on read; an entry that no longer validates is dropped, not raised — ক্যাশে রাখা উত্তর আবার পড়ার সময় schema-র সাথে না মিললে বাদ যায় |
| **Elapsed time** | [common/clock.py](../backend/src/common/clock.py) | `monotonic_ms` | Durations only — the wall clock can step backwards and report a negative latency |
| **Query expansion** | [rag/preprocessing/query_rewrite.py](../backend/src/rag/preprocessing/query_rewrite.py) | `expand_regulatory_terms`, `QueryRewriter.rewrite` | Measured in the ablation, not enabled by default |
| **Upload safety** | [corpus/uploads.py](../backend/src/corpus/uploads.py) | `safe_filename`, `store_upload` | The filename becomes both a path and the doc id |

> **The frontend computes no metrics.** [utils/metrics.js](../frontend/src/utils/metrics.js) only formats and colours. A metric computed in two places eventually disagrees with itself, and then the number in the UI and the number in the README are both defensible and different.
>
> **ব্রাউজারে কোনো metric হিসাব হয় না** — শুধু ফরম্যাট আর রং। দুই জায়গায় হিসাব করলে একদিন UI আর README আলাদা সংখ্যা দেখাবে।

---

## 4. Follow one question through the system — একটা প্রশ্ন কীভাবে উত্তর হয়

Nine steps, in order. Each row is the exact file to open.

```
POST /api/v1/ask   { "question": "What is the cash transaction reporting threshold?" }
```

| # | Step | File | What happens |
|---|---|---|---|
| 1 | Correlation id | [middleware.py](../backend/src/middleware.py) | A request id is assigned so every later log line can be tied back |
| 2 | Rate limit | api/middleware.py | `/ask` is limited tightly — it calls an LLM |
| 3 | Authenticate | [auth/dependencies.py](../backend/src/auth/dependencies.py) | Token verified, **user row re-read** (a token is a snapshot) |
| 4 | Build the pipeline | api/deps.py | Thin object around the *shared* models and this request's session |
| 5 | Cache check | [rag/service.py](../backend/src/rag/service.py) | Key = question + **config fingerprint** + model |
| 6 | Retrieve | [rag/retrieval/](../backend/src/rag/retrieval/) | Dense + sparse → RRF. Provenance kept on every passage |
| 7 | Rerank | [llm/reranker.py](../backend/src/llm/reranker.py) | Cross-encoder scores 20 pairs, keeps 5 |
| 8 | Generate | [rag/generation/](../backend/src/rag/generation/) | Abstention check → prompt → citations → **amount guardrail** |
| 9 | Audit | [audit/service.py](../backend/src/audit/service.py) | One hash-chained row, committed with the answer |

**Three things in step 8 are worth opening the file for:**

- the abstention floor is applied **only** to normalised rerank scores — RRF values live around 0.03 and comparing them to a 0.25 floor would abstain on every question;
- a citation marker pointing outside the supplied passages is **dropped**, because a fabricated citation is worse than none;
- every monetary figure in the answer is checked against the context, and a figure that is not there is flagged.

ধাপ ৮-এ তিনটে জিনিস: (১) abstention floor শুধু rerank score-এর উপর,
কারণ RRF score-এর scale আলাদা; (২) বানানো citation marker বাদ দেওয়া হয়;
(৩) উত্তরের প্রতিটা টাকার অঙ্ক context-এ আছে কি না যাচাই করা হয়।

---

## 5. Follow one ingestion — corpus কীভাবে index হয়

```bash
clauselens ingest --reset
```

| # | Step | File | Note |
|---|---|---|---|
| 1 | Resolve the directory | [rag/ingestion.py](../backend/src/rag/ingestion.py) | **Containment-checked.** Without this the endpoint is a filesystem read primitive |
| 2 | Load | [rag/extraction.py](../backend/src/rag/extraction.py) | Page markers injected as `[[PAGE:n]]` sentinels |
| 3 | Skip unchanged | services/ingest.py | By content hash — re-embedding identical text is waste |
| 4 | Chunk | [rag/semantic/chunks.py](../backend/src/rag/semantic/chunks.py) | Three strategies; `section` by default |
| 5 | Embed | [llm/embeddings.py](../backend/src/llm/embeddings.py) | Disk cache keyed by `sha256(model + text)` |
| 6 | Verify dimension | rag/embeddings.py | **Before** the first vector is written |
| 7 | Write | [providers/vector_store/pgvector.py](../backend/src/providers/vector_store/pgvector.py) | `ON CONFLICT DO UPDATE` — idempotent |
| 8 | Rebuild sparse index | [rag/service.py](../backend/src/rag/service.py) | **Forgetting this is silent**: dense works, sparse returns nothing, hybrid degrades to dense-only |
| 9 | Invalidate cached answers | services/cache.py | A new corpus means the old answers' evidence is gone |
| 10 | Commit once | services/ingest.py | Documents, chunks, vectors, run record and audit row together |

---

## 6. Follow one evaluation — eval কীভাবে চলে

```bash
clauselens evaluate          # free, no LLM
clauselens evaluate --full   # + answer judging
```

| # | Step | File | Note |
|---|---|---|---|
| 1 | Load labels | [harness/golden.py](../backend/src/harness/golden.py) | JSONL or the database table |
| 2 | Validate labels | eval/golden.py | **Catches the most common RAG eval bug** — a strategy change breaks every chunk id |
| 3 | Cost guard | [llm/cost.py](../backend/src/llm/cost.py) | Projects spend *before* the first billable call |
| 4 | Warm up | [harness/runner.py](../backend/src/harness/runner.py) | One untimed retrieval, so a cold model load is not reported as steady-state latency |
| 5 | Retrieve per question | eval/runner.py | At the **ceiling depth**, not `FINAL_TOP_K` |
| 6 | Score | [harness/metrics.py](../backend/src/harness/metrics.py) | Unlabelled questions **excluded**, not scored zero |
| 7 | Judge answers | [harness/judge.py](../backend/src/harness/judge.py) | Full mode only; a separate model |
| 8 | Bootstrap intervals | [harness/stats.py](../backend/src/harness/stats.py) | Every metric gets one |
| 9 | Diagnose | eval/metrics.py | `diagnose()` — one line per question, naming the fix |
| 10 | Persist | [harness/router.py](../backend/src/harness/router.py) | With the configuration that produced it |

---

## 7. Frontend map — frontend কোথায় কী

```
frontend/src/
├── main.jsx                  entry: validate env → paint brand tokens → mount
├── app/
│   ├── providers/            ErrorBoundary → Query → Theme → Auth → Router
│   ├── layouts/AppShell.jsx  renders the sidebar from config/navigation.jsx
│   └── routes/AppRoutes.jsx  every screen lazily loaded, each behind the
│                             role its navigation entry declares
├── lib/
│   ├── api-client.js         the ONLY place a token is touched
│   └── query-client.js       retry policy: never retry a 4xx
├── shared/
│   ├── config/environment.js the ONLY place import.meta.env is read
│   ├── config/branding.js    .env → CSS variables + antd tokens
│   └── charts/               validated palette + two chart components
├── components/               shared UI: QueryState, RoleGuard, PassageCard,
│                             AnswerFeedback…
├── utils/                    currency · metrics · format · validators · roles
└── features/<kebab-case>/    one directory per screen, each with services/
```

**The three files that carry the rules:**

| File | Rule it enforces |
|---|---|
| [lib/api-client.js](../frontend/src/lib/api-client.js) | The access token lives in a module variable, **never `localStorage`**. One refresh serves every concurrent 401 — firing N refreshes would present an already-rotated token and trip the backend's reuse detector, logging the user out for being logged in. |
| [shared/config/environment.js](../frontend/src/shared/config/environment.js) | The only reader of `import.meta.env`, and the only place a default lives — the Dockerfile declares its build arguments empty so it cannot hold a second copy. Validated at startup, so a misconfigured frontend fails visibly instead of rendering a page that cannot reach its API. |
| [config/navigation.jsx](../frontend/src/config/navigation.jsx) | One list of screens with each one's label, icon, feature flag and **minimum role**. The sidebar renders it and the router guards with it, so a menu entry and the route behind it cannot disagree. |
| [scripts/resolve_api_origin.mjs](../frontend/scripts/resolve_api_origin.mjs) | Prints the origin the served CSP must allow, taken from `VITE_API_BASE_URL` or, failing that, from `environment.js`'s own default. Run during the image build; the build fails if the substitution does not land. |
| [shared/charts/chart-tokens.js](../frontend/src/shared/charts/chart-tokens.js) | The categorical palette was **validated, not chosen by eye**. The brand indigo was rejected: tritan ΔE 6.3 against the teal. Violet scores 17.0. |
| [features/ask/services/ask-services.js](../frontend/src/features/ask/services/ask-services.js) | A streamed draft is accumulated in `draft` and never in `answer`, and the `answer` event clears it. No component can render unvalidated text believing it is the result. |

---

## 8. Common changes, and the exact file — কী বদলাতে কোন ফাইল

| You want to… | Edit | Then |
|---|---|---|
| Rename the product, change colours | [frontend/.env](../frontend/.env.example) + [backend/.env](../backend/.env.example) §1 | Rebuild the frontend (Vite inlines at build time) |
| Switch to Gemini / OpenAI / Anthropic | `backend/.env` §15 — `LLM_PROVIDER`, `LLM_TIER` | Restart. Nothing else. |
| Use a different Ollama model | `backend/.env` — `OLLAMA_MODEL` | Restart |
| Change the judge | `backend/.env` §16 — `JUDGE_MODEL` | Restart |
| Tune retrieval | `backend/.env` §13 | Nothing — the cache invalidates itself via the fingerprint |
| Add a chunking strategy | [rag/semantic/chunks.py](../backend/src/rag/semantic/chunks.py) + `ChunkingStrategy` in [rag/constants.py](../backend/src/rag/constants.py) | Add a letter to `STRATEGY_LETTER`; re-label the golden set |
| Add a metric | [harness/metrics.py](../backend/src/harness/metrics.py) → `METRIC_FUNCTIONS` | It is then bootstrapped and significance-tested automatically |
| Add an LLM provider | [providers/llm/](../backend/src/providers/llm/) + one line in [providers/llm/__init__.py](../backend/src/providers/llm/__init__.py) | ~30 lines; retries and usage are inherited |
| Swap the vector database | New class in [providers/vector_store/](../backend/src/providers/vector_store/) + one line in its `__init__.py` | Satisfy the `VectorStore` Protocol |
| Add an API endpoint | [api/v1/](../backend/src/api/v1/) + a DTO in [rag/schemas.py](../backend/src/rag/schemas.py) | Keep the handler thin |
| Add a screen | `frontend/src/features/<kebab-case>/` | Register in [AppRoutes.jsx](../frontend/src/app/routes/AppRoutes.jsx) and in [config/navigation.jsx](../frontend/src/config/navigation.jsx), which carries the label, flag and minimum role both the menu and the router read |
| Restrict a screen to a role | [config/navigation.jsx](../frontend/src/config/navigation.jsx) | Change `minimumRole` — the sidebar hides it and the router shows the 403 explanation. The API enforces it independently; the UI only avoids blank panels |
| Change the API address an image talks to | `--build-arg VITE_API_BASE_URL=…` | Nothing else: the bundle and the served CSP both take it from there |
| Add a golden question | UI → Golden Set, or [data/golden/questions.jsonl](../data/golden/questions.jsonl) | `clauselens golden validate` |
| Use real documents | Drop files in `data/corpus/` | `clauselens ingest --reset && clauselens golden validate` |
| Run the embedder/reranker on the Mac GPU or a CUDA card | `backend/.env` §21 — `TORCH_DEVICE=mps` \| `cuda` | Restart, then `make device-info` to confirm the **Actually on** column |
| Force the generator onto GPU or CPU | `backend/.env` §21 — `LLM_ACCELERATOR`, `LLM_GPU_LAYERS` | Restart; `make device-info` reads Ollama's own placement |
| Add a metric **series** (Prometheus, not the harness) | [common/metrics.py](../backend/src/common/metrics.py) — declare it on the private registry | Record it where the work happens, never in a route. Labels must stay a closed set: no question text, no user, no document id |
| Turn tracing on | `backend/.env` §22 — `TRACING_ENABLED`, `OTEL_EXPORTER_OTLP_ENDPOINT`, and `pip install -e "backend[otel]"` | [common/tracing.py](../backend/src/common/tracing.py) degrades to a warning if the SDK is absent |
| See the dashboards | `make observability-up` | Prometheus on 9090, Grafana on 3000, provisioned from [infra/observability/](../infra/observability/) |
| Measure latency under load | [scripts/loadtest.py](../scripts/loadtest.py) via `make loadtest` | Retrieval only; generation is excluded so one local model does not dominate |
| Recapture the screenshot gallery | [frontend/scripts/capture_screenshots.js](../frontend/scripts/capture_screenshots.js) via `npm run screenshots` | Needs a live API and an indexed corpus; it refuses to run against either being absent |
| Recapture the role-by-role control gallery | [frontend/scripts/capture_role_screenshots.js](../frontend/scripts/capture_role_screenshots.js) via `npm run screenshots:roles` | Signs in as all four demo roles, reads every visible control out of the live DOM, numbers it, and writes `docs/screenshots/roles/` plus `control-inventory.json`. Needs `DEMO_PASSWORD`; it carries no credential of its own |
| Which role is given which screen and which button | [frontend/src/config/navigation.jsx](../frontend/src/config/navigation.jsx) (menu and route), each screen's `RoleGuard` (controls), [ENGINEERING-GUIDE §6.6](../ENGINEERING-GUIDE.md#66-every-screen-every-control-role-by-role) (the recorded result) | The guide section is generated from the live DOM, not written by hand |
| Add a file the Docker image needs | the Dockerfile **and** git | [scripts/check_build_context.py](../scripts/check_build_context.py) fails the gate if a COPY source is untracked — git cannot store an empty directory |

---

## 9. Where the configuration lives — কনফিগ কোথায়

Three files, each owned by the thing it configures. **No secret is ever
duplicated.**

তিনটে ফাইল, প্রতিটার মালিক আলাদা। কোনো secret দুবার লেখা নেই।

| File | Owns | Secrets? |
|---|---|---|
| [.env](../.env.example) | docker compose: ports, project name | **No** |
| [backend/.env](../backend/.env.example) | DB credentials, JWT key, LLM keys, all RAG tuning, accelerator selection, observability. 199 variables in 22 sections. | **Yes** |
| [frontend/.env](../frontend/.env.example) | `VITE_*` build-time public config and branding | **No — Vite inlines these into the bundle** |

The database credential is written **once**, in `backend/.env`. Compose
feeds that same file to both the `api` service and the `postgres`
container, so there is no second copy to drift.

**Verified in CI.** [scripts/check_env_docs.py](../scripts/check_env_docs.py)
asserts that every documented variable exists in the settings model and
every settings field is documented — currently 199 backend and 59 frontend,
exactly matched. A variable documented but not implemented is silently
ignored; one implemented but not documented is invisible to whoever
deploys this. Neither produces a stack trace, which is why it is checked.
