# ClauseLens — backend

FastAPI service, retrieval pipeline and evaluation harness.
Full documentation lives at the repository root: [`../README.md`](../README.md),
with the engineering guide in [`../ENGINEERING-GUIDE.md`](../ENGINEERING-GUIDE.md) —
Part II describes this service as it stands; the step-by-step build plan is
its Part V appendix.

## Layout

| Path | Responsibility |
|------|----------------|
| `src/main.py` · `config.py` · `database.py` · `exceptions.py` | Application-wide concerns. One entry point, one settings object, one engine, one error shape. |
| `src/api/v1/router.py` | The one central router. Every domain router mounts here; nothing mounts itself on the app. |
| `src/auth/` · `audit/` · `corpus/` · `harness/` · `meta/` | Domain modules. Each owns its router, schemas, ORM models, service and constants. |
| `src/rag/` | `extraction` → `semantic/chunks` → `retrieval/` → `generation/`. Each stage is its own module. |
| `src/llm/` | The vendor-neutral model layer: client, embeddings, reranker, prompts, cost. Shared by RAG and the harness; never duplicated. |
| `src/guardrails/` | Content-safety checks applied at defined checkpoints — including the monetary-figure guardrail. |
| `src/providers/` | External-service boundaries: LLM vendors and vector stores. The only place a vendor is named. |
| `src/evaluation/` | Framework-neutral evaluation contracts and adapters only. The offline suites live in the top-level `evaluation/`. |
| `src/common/` | Genuinely reusable, domain-agnostic code: logging, money, clock, hashing, schemas, security helpers. |
| `src/cli.py` | One command-line entry point for every operation. |

## Install

```bash
python3.12 -m venv ../.venv && source ../.venv/bin/activate

pip install -e ".[dev]"            # base: no model download, CI-fast
pip install -e ".[local,dev]"      # + local embeddings and reranking
pip install -e ".[cloud]"          # + Gemini / OpenAI / Anthropic SDKs
pip install -e ".[chroma]"         # + the Chroma vector-store adapter
```

`[dev]` alone is enough to run the full unit-test suite: tests use a
deterministic hash embedder and the `echo` LLM stub, so no model, no API key
and no network are required.

## Configuration

```bash
cp .env.example .env
```

`.env.example` is the documented contract — every variable is explained in
place, grouped into twenty numbered sections. Nothing in the codebase reads
`os.environ` directly; `core/config.py` is the only reader, and it validates
on import so a bad value fails on boot rather than becoming a wrong answer.

## Run

```bash
make -C .. dev          # api + web + postgres + redis
make -C .. ingest       # index the corpus
make -C .. eval         # retrieval metrics, free
make -C .. ablation     # six-configuration comparison
```

See `make -C .. help` for the full list.
