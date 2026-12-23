# Contributing to ClauseLens

**কোড লেখার আগে যে নিয়মগুলো জানা দরকার / The rules this codebase holds
itself to.** Each one exists because breaking it has a concrete cost,
stated below.

ClauseLens is one application: one `src/` package, one FastAPI entry
point, one settings object, one database engine.

---

## 1. Structure

- Before adding or moving modules, read
  [`docs/adr/0008-canonical-backend-structure.md`](docs/adr/0008-canonical-backend-structure.md)
  — the adopted layout and its five recorded deviations.
- Imports across packages are **absolute**: `from src.auth import constants`.
  No relative imports, including inside functions.
- Every Python directory under `src/` has an `__init__.py`.
- Reuse an existing module before adding one. Check
  [`docs/code-navigation.md`](docs/code-navigation.md) §3 first — every
  calculation in this project is listed there with its file and function,
  and each is defined in exactly one place.

## 2. Standards — read the matching document before writing the code

| You are writing | Read first |
|---|---|
| A route, service, client, worker or background job | [`docs/standards/ASYNC_EXECUTION.md`](docs/standards/ASYNC_EXECUTION.md) — note [ADR 0004](docs/adr/0004-synchronous-sqlalchemy.md): handlers are `def`, not `async def`, because the expensive work here is CPU-bound |
| A Pydantic schema, settings field, serialization or structured LLM output | [`docs/standards/PYDANTIC_STANDARDS.md`](docs/standards/PYDANTIC_STANDARDS.md) — requests inherit `_Request` (`extra="forbid"`), responses inherit `_Response`, both from `src/common/schemas/base.py` |
| A dependency, route signature, auth or permission check, OpenAPI metadata, DB model, query, migration or lint setting | [`docs/standards/API_CONVENTIONS.md`](docs/standards/API_CONVENTIONS.md) — reuse the existing `Require*` dependencies rather than re-checking roles in a handler |
| A user-facing LLM call, RAG answer, document ingestion or gateway target | [`docs/standards/GUARDRAILS.md`](docs/standards/GUARDRAILS.md), and place its checkpoints. A new LLM surface without input and output checks is incomplete |
| A new RAG stage, structured output, citation format or retrieval change | [`docs/standards/AI_EVALUATION.md`](docs/standards/AI_EVALUATION.md) — state **how it is evaluated**: deterministic checks first, judged metrics second. Register the metric in `src/evaluation/registry.py` and add it to `evaluation/config/metrics.yaml`; `make eval-config-check` enforces that the two agree. Never call a live judge from `tests/` |
| Authentication, tokens, permissions, input or upload handling, outbound requests, response headers, rate limits, audit events or secrets | [`docs/standards/API_SECURITY.md`](docs/standards/API_SECURITY.md), with matching tests under `backend/tests/security/` |
| The first agent | [`docs/standards/AGENT_SECURITY.md`](docs/standards/AGENT_SECURITY.md) — there are none today |

Items marked 🟡 in those documents are **unapproved decisions**. Raise them
before choosing one.

## 3. Frontend

- JSX + JSDoc, **no TypeScript**. antd 5 design tokens only — never
  override `.ant-*`. Tailwind for layout. Feature-sliced under
  `src/features/<kebab-case>/`.
- The frontend computes **no metrics**. `utils/metrics.js` formats and
  colours; every number is calculated in the backend, once.

## 4. This is a financial application

- Money is `Decimal`, never `float`. `src/common/money.py` **rejects** a
  `float` argument rather than converting it.
- A monetary figure in an answer that appears in no retrieved passage is
  the most damaging error this system can make. The guardrail that catches
  it is `src/guardrails/validators/monetary_figures.py`; its target is
  0.000 and it is a CI threshold.
- The audit trail is append-only and hash-chained. The verifier checks
  content **and** linkage — a verifier that only recomputes each row's own
  hash cannot detect a deleted row.
- Abstention is a correct outcome, typed and measured. Never make the
  system answer when it should decline.

## 5. Numbers in documentation

- Every figure in [`README.md`](README.md) and in
  [`ENGINEERING-GUIDE.md`](ENGINEERING-GUIDE.md) — which carries the system
  as built, the benchmarks in §8 and the honest assessment in §9 — must be
  one that was actually measured, with the command that reproduces it. If a number
  cannot be regenerated, remove it rather than rounding it.
- When a measured number changes, update it everywhere in the same change.
  `grep` for the old value before finishing.
- Never report a test count or a passing gate that was not actually run.

## 6. Documentation language

`ENGINEERING-GUIDE.md`, `docs/`, `.env.example` and code comments are
**bilingual** — Bengali and English — per this project's convention.

## 7. Before calling a change done

```bash
make verify     # format · lint · tests · env docs · eval config · web build
```
