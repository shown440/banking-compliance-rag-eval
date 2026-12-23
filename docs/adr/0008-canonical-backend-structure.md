# ADR 0008 — Adopting the canonical FastAPI + RAG backend structure

**Status:** Accepted · **Date:** 2026-12-22

## Context

The backend was originally laid out as a single installable package,
`src/compliance_rag/`, divided by technical layer: `core/`, `domain/`,
`db/`, `rag/`, `eval/`, `services/`, `api/`. That layout was coherent and
fully tested, but it was this project's own invention.

The `production-fast-api-template` skill defines a **canonical structure**
for a unified FastAPI + RAG + Agentic AI backend: one `src/` package, one
FastAPI entry point, one central router, domain-oriented modules, and a
shared model layer (`llm/`), content-safety layer (`guardrails/`) and
external-service boundary (`providers/`) that RAG consumes rather than
duplicates.

The skill's section 12 does **not** require retrofitting an existing
project — new code must follow the rules, and a breach of a 🟢 convention
must be explained. Restructuring was therefore a choice, not an
obligation, and it was taken deliberately: a companion project in the same
portfolio already follows the canonical tree, and two backends with two
different structures invite the question "which one is your actual
convention?"

একই portfolio-র আরেকটা প্রজেক্ট ইতিমধ্যে canonical tree মানে। দুইটা
backend-এ দুই রকম গঠন থাকলে প্রশ্ন ওঠে — আসল convention কোনটা?

## Decision

**The backend is restructured to the canonical tree.** `src/` is the
package; every import is absolute (`from src.x import y`), as structure
rule 12 requires.

72 modules were moved or split:

| Was | Is now |
|---|---|
| `compliance_rag/core/config.py` | `src/config.py` |
| `compliance_rag/core/errors.py` + `api/errors.py` | `src/exceptions.py` (types **and** handlers) |
| `compliance_rag/db/{base,session}.py` | `src/database.py` |
| `compliance_rag/core/{logging,money,clock,branding}.py` | `src/common/` |
| `compliance_rag/core/security.py` | `src/auth/security.py` (passwords) + `src/auth/tokens.py` (JWT) |
| `compliance_rag/core/hashing.py` | `src/common/hashing.py` (identity) + `src/audit/chain.py` (tamper-evidence) |
| `compliance_rag/core/enums.py` | each module's own `constants.py` |
| `compliance_rag/api/deps.py` | `common/`, `auth/`, `rag/` and `llm/dependencies.py` |
| `compliance_rag/domain/{models,schemas}.py` | each module's own `schemas.py` |
| `compliance_rag/rag/retrieval.py` | `rag/retrieval/{semantic_search,bm25,rrf,mmr,hybrid_retriever}.py` |
| `compliance_rag/rag/generate.py` | `rag/generation/{service,context_builder,citations,schemas,validation}.py` + `guardrails/validators/monetary_figures.py` |
| `compliance_rag/rag/{embeddings,rerank,prompts}.py` | `src/llm/` |
| `compliance_rag/services/llm/providers/` | `src/providers/llm/` |
| `compliance_rag/rag/store/` | `src/providers/vector_store/` |
| `compliance_rag/eval/` | `src/harness/` |
| `compliance_rag/api/v1/<domain>.py` | each domain's own `router.py` |

`tests/` now mirrors `src/`, and the offline evaluation suites live in a
top-level `evaluation/` directory that imports from `src/` and is never
imported by it.

## Consequences

### What it bought

**Each calculation is now testable where it lives.** Splitting
`retrieval.py` turned RRF fusion and MMR from private methods into pure
functions, so `reciprocal_rank_fusion(dense, sparse, k)` can be tested
against hand-built rankings with no store, no embedder and no retriever.
Same for `build_context(retrieved, budget)` — the truncation test now
states the budget it is testing instead of patching a settings object to
produce one.

**One duplication was removed in the process.** Three code paths —
dense-only, sparse-only, and the non-hybrid branch — each constructed
`Retrieved` from the same fields. A change to provenance had to be made in
three places, and missing one would have silently mislabelled which
retriever found a passage, which is precisely the information the ablation
rests on. They now share `as_retrieved(scored, method)`.

**The monetary guardrail is a guardrail.** It was a static method on
`AnswerGenerator`; it is now `guardrails/validators/monetary_figures.py`,
in the layer whose job is content safety.

### What it cost

**A large, mechanical change with no behavioural payoff of its own.** 72
files moved, 284 relative imports rewritten to absolute. The suite —
299 tests — passes unchanged in substance, which is the evidence that
nothing was lost, but passing an unchanged suite is also the proof that
users gain nothing directly.

**Two cycles had to be broken**, both created purely by filing a class in
the tidier-looking place:

- `AskResponse` is a one-field envelope around `Answer`. Keeping it with
  the other RAG API schemas made `rag/schemas.py` import
  `rag/generation/schemas.py` while the latter imported the former. It now
  lives beside `Answer`, whose shape determines it.
- `canonical_json` was private (`_canonical`) in the old hashing module.
  `audit/chain.py` genuinely needs it, so it is public now — a private
  name imported across modules is a contract pretending not to be one.

## Deviations from the canonical structure

Each of these breaks a 🟢 convention. They are listed so a reviewer sees
them stated rather than discovers them.

### 1. Settings stay in one class, not per-module `config.py`

The skill asks for per-component settings classes with their own prefixes
(`RAG_`, `LLM_`, `AUTH_`). ClauseLens keeps **one** `Settings` in
`src/config.py` holding all 187 variables.

**Why.** The variables are a documented public contract: `.env.example`
explains each one in place, and `scripts/check_env_docs.py` fails CI if
the documentation and the code disagree (187/187). Splitting into prefixed
classes would **rename almost every variable**, breaking every existing
`.env`, the deployment configuration and the published documentation — to
gain a structural property no reader of this project has asked for. The
single class is also what makes `retrieval_fingerprint()` possible: one
hash over every setting that affects a result, which is recorded on every
answer and every evaluation row.

একটাই Settings — কারণ ১৮৭টা variable নথিভুক্ত চুক্তি, আর CI সেটা যাচাই
করে। prefix দিয়ে ভাগ করলে প্রায় প্রতিটা নাম বদলাত, আর চলমান `.env`
ভেঙে যেত।

### 2. `src/harness/` holds evaluation code that the skill places outside `src/`

The skill puts metric suites and runners in the top-level `evaluation/`,
and says `src/` must never import from there.

**Why.** In ClauseLens, running an evaluation **is a product feature**: the
UI starts a run, the API serves its progress and results, and the rows are
stored in `rag_eval`. Code the API calls on a request has to be importable
by the application. So the API-triggered harness lives in `src/harness/`,
and the top-level `evaluation/` holds the offline suites, datasets,
thresholds and reports — importing `src.harness.metrics` rather than
redefining a single formula. The one-way rule is preserved in the
direction that matters: `src/` does not import `evaluation/`.

### 3. `src/evaluation/` and `src/harness/` both exist

A consequence of (2), and the naming is deliberate: `src/evaluation/` is
the framework-neutral **contract** layer the skill specifies (schemas,
registry, lazily-importing adapters); `src/harness/` is the **product
feature**. Same subject, different jobs.

### 4. No `agents/`, `cognition/` or `execution/` implementation

ClauseLens has no agents, so those packages are absent rather than
scaffolded empty — with one exception: `src/execution/` exists for the
thread-offload helpers the async rules reserve it for. See
[`docs/standards/AGENT_SECURITY.md`](../standards/AGENT_SECURITY.md), which
records the absence explicitly, because "no agents" and "no agent security"
look the same in a repository and mean opposite things.

### 5. Background work is synchronous, not SQS → worker

The skill routes ingestion and batch evaluation through a queue to a
worker service. ClauseLens runs them synchronously, and ingestion of the
corpus takes seconds.

**Why.** A queue, a DLQ, visibility timeouts and a second deployable are
the right answer at production scale and the wrong one for a portfolio
project, where they would be untested surface area. This is recorded as a
known limitation rather than a solved problem.

## Verification

```bash
make verify          # format · lint · 299 tests · env docs · eval config · web build
make check-env       # 187/187 backend, 58/58 frontend
make device-info     # the models still load and report their device
```

## Related

- [ADR 0001](0001-postgres-pgvector-as-system-of-record.md) — one database, which deviation (1) depends on
- [ADR 0004](0004-synchronous-sqlalchemy.md) — why `def` handlers, which the async rules bear on
- [`docs/standards/`](../standards/) — the adopted conventions themselves
