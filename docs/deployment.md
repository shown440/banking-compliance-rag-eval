# Deployment — design to production

**ডিজাইন থেকে ডিপ্লয়মেন্ট — প্রতিটা ধাপ**

Every stage, from a clone to a running deployment, with the failure mode
each step prevents.

---

## Table of contents

1. [Local development](#1-local-development--লোকাল-সেটআপ)
2. [Docker Compose](#2-docker-compose--পুরো-stack-container-এ)
3. [Pre-deployment checklist](#3-pre-deployment-checklist)
4. [Fly.io](#4-flyio)
5. [Any container platform](#5-any-container-platform)
6. [Database operations](#6-database-operations)
7. [Observability](#7-observability)
8. [Rollback](#8-rollback)
9. [What is deliberately not here](#9-what-is-deliberately-not-here)

---

## 1. Local development — লোকাল সেটআপ

```bash
git clone https://github.com/shown440/banking-compliance-rag-eval.git
cd banking-compliance-rag-eval

make up               # build → postgres → migrate → seed → ingest → validate → api → web
```

`make up` is the whole thing, and it needs nothing installed on the host but
Docker. Each step is gated on the one before it: the API container does not
start until the migrations have run and the corpus has been ingested and
every golden label has resolved against the live index.

`make up`-ই যথেষ্ট — হোস্টে Docker ছাড়া আর কিছু লাগে না। প্রতিটা ধাপ আগেরটা
সফল হলে তবেই চলে।

For a host-side workflow instead:

```bash
make install          # venv + backend[local,dev] + npm install
make env              # copy the three .env.example files (never overwrites)
make secret           # paste the value into backend/.env → JWT_SECRET_KEY
make up-db            # postgres + redis in containers, the rest on the host
```

Then, in two terminals:

```bash
make api              # http://localhost:8000/docs
make web              # http://localhost:5173
```

Sign in with `analyst@example.com` / `ChangeMe#2026`.

### Running with no database at all

```bash
VECTOR_STORE=memory clauselens evaluate
VECTOR_STORE=chroma clauselens ask "What is the reporting threshold?"
```

Both exercise the full pipeline. Someone reading the code can measure the
system before installing anything.

---

## 2. Docker Compose — পুরো stack container-এ

```bash
make serve                        # api + web + postgres + redis
docker compose --profile llm up -d  # also runs Ollama in a container
```

| Service | Image | Port | Note |
|---|---|---|---|
| `postgres` | `pgvector/pgvector:pg16` | 5433 | 5433, so an existing local Postgres on 5432 is untouched |
| `redis` | `redis:7-alpine` | 6379 | Capped at 256 MB, LRU eviction |
| `migrate` | the API image | — | Runs to completion, then exits |
| `api` | built from `backend/` | 8000 | Starts only after `migrate` succeeds |
| `web` | nginx serving the built SPA | 5173 | |
| `ollama` | `ollama/ollama` | 11434 | `--profile llm` only |

### The credential is written once

`backend/.env` is fed to **both** the `api` service and the `postgres`
container, because the Postgres image reads `POSTGRES_USER`,
`POSTGRES_PASSWORD` and `POSTGRES_DB` under exactly those names. Only the
*hostnames* are overridden in compose — `localhost` from a laptop is
`postgres` inside the network.

One credential, one file, no second copy to drift.

### If Ollama is already installed natively

Skip the `llm` profile. The API reaches the host at
`host.docker.internal:11434`, which is the default. A native install is
faster and can use the GPU.

---

## 3. Pre-deployment checklist

The settings validator **refuses to boot** with `APP_ENV=production`
unless every item below is satisfied. It is not advisory.

```python
# core/config.py :: _secrets_present_in_production
JWT_SECRET_KEY        >= 32 characters          → make secret
POSTGRES_PASSWORD     not the placeholder
ENABLE_API_DOCS       false                      → /docs is not public
COOKIE_SECURE         true                       → cookies only over HTTPS
DEMO_*_PASSWORD       changed or removed
```

That check exists because a copy-pasted `.env` reaching a public URL with
a guessable JWT key is the single most likely way this system gets
compromised, and a README warning does not prevent it.

| Also do this | Why |
|---|---|
| `LOG_FORMAT=json` | Machine-parseable for log shipping |
| `CORS_ALLOW_ORIGINS` = the exact web origin | A wildcard is rejected outright — credentials travel as a cookie |
| `RATE_LIMIT_ENABLED=true` | On by default |
| `EVAL_GATE_ENABLED=true` | Makes retrieval quality a build gate |
| `AUDIT_RECORD_QUESTION_TEXT` | Turn **off** if user questions are themselves sensitive |
| Review `MAX_SPEND_USD_PER_RUN` | If a paid provider is selected |

---

## 4. Fly.io

```bash
fly launch --no-deploy
fly volumes create clauselens_data --size 3 --region sin
fly postgres create --name clauselens-db --region sin
fly postgres attach clauselens-db

fly secrets set \
  JWT_SECRET_KEY="$(clauselens secret)" \
  GEMINI_API_KEY="your-key"

fly deploy
fly ssh console -C "alembic upgrade head"
fly ssh console -C "clauselens users seed"   # development only
```

See [infra/fly/fly.toml](../infra/fly/fly.toml).

### Two constraints worth knowing before you try

**Memory.** The embedding model (~80 MB) plus the cross-encoder (~90 MB)
plus torch's runtime is tight in 512 MB. Use 1 GB, or deploy with
`USE_RERANK=false` and say so in the README — that is an honest
engineering trade-off, and the ablation reports what reranking is worth.

**pgvector.** Fly Postgres does not enable the extension by default:

```bash
fly postgres connect -a clauselens-db
CREATE EXTENSION IF NOT EXISTS vector;
```

If it is unavailable, `VECTOR_STORE=chroma` with a mounted volume works —
at the cost of a per-machine index, which is exactly the trade-off
[ADR 0001](adr/0001-postgres-pgvector-as-system-of-record.md) describes.

---

## 5. Any container platform

The images are plain OCI containers with no platform-specific assumptions.

```bash
docker build -t clauselens-api:1.0.0 ./backend
docker build -t clauselens-web:1.0.0 \
  --build-arg VITE_API_BASE_URL=https://api.example.com \
  ./frontend
```

**`VITE_*` values are build arguments, not runtime environment.** Vite
inlines them into the bundle, so the web image is environment-specific by
construction — a different API URL is a different image. That is the
honest consequence of shipping a static bundle, and why the values live in
`frontend/.env` and pass through compose as `--build-arg`.

**The served CSP follows `VITE_API_BASE_URL` automatically.** The nginx in
the web image sends a `Content-Security-Policy` whose `connect-src` names
the API origin, and the browser blocks every call to any other origin. The
origin is substituted during the image build by
[`frontend/scripts/resolve_api_origin.mjs`](../frontend/scripts/resolve_api_origin.mjs)
from the same build argument the bundle is compiled with, so there is
nothing to keep in step by hand. Check it on a built image with:

```bash
curl -sI http://localhost:5173/ | grep -i content-security-policy
```

This used to be a literal `http://localhost:8000` with a comment asking the
operator to remember. An image built for any other address then served a
working login form that never responded, because the CSP blocked its own
API and said so only in the browser console — defect 31 in the engineering
guide's register.

**No `VITE_*` default lives in the Dockerfile.** Every build argument is
declared empty, and the defaults come from
`frontend/src/shared/config/environment.js`, which `.env.example` mirrors.
Overriding one is still just `--build-arg`. The reason for the rule is
defect 30: a second copy of the brand colour in the Dockerfile kept its
old value after the colour was corrected elsewhere, and every container —
but neither a laptop build nor CI — served a palette that fails WCAG 2.1
AA contrast.

| Requirement | Value |
|---|---|
| API memory | 1 GB with reranking, 512 MB without |
| API CPU | 1 vCPU minimum; reranking is CPU-bound |
| Postgres | 16+ with pgvector ≥ 0.5 |
| Startup probe | `GET /api/v1/health`, **120 s grace** — two models load from disk |
| Writable paths | `/app/data`, `/app/.cache`, `/app/.chroma` only |
| Runs as | uid 10001, non-root |

---

## 6. Database operations

```bash
make migrate                 # apply
make migrate-sql             # print the SQL for a DBA to review first
make migrate-down            # roll back one revision
make migration m="what changed"
```

`migrate-sql` exists because in a regulated environment a DBA reviews the
statements before they touch production, and a migration nobody can read
ahead of time will not be approved.

### Backup

```bash
docker compose exec postgres pg_dump -U clauselens_app -Fc clauselens > backup.dump
```

One dump covers documents, vectors, golden labels, evaluation history and
the audit chain, because they are one database. That is the operational
payoff of [ADR 0001](adr/0001-postgres-pgvector-as-system-of-record.md).

### After an embedding-model change

```bash
make reindex                 # destructive: deletes and re-embeds every chunk
make golden                  # labels survive unless the CHUNKING strategy changed
```

---

## 7. Observability

### Health

`GET /api/v1/health` is unauthenticated and deliberately verbose — a
reviewer should see the entire active configuration without reading code:
which retrievers are on, which models are in use, whether the judge is
independent of the generator, and whether the deployment can bill anyone.

It returns `degraded` rather than failing when the database is
unreachable, because an orchestrator needs to distinguish partial failure
from total failure.

### Metrics — `GET /api/v1/metrics`

Prometheus exposition from a **private** registry, so nothing a
dependency decides to export appears here. Four families: request count
and duration by route **template**, per-stage RAG latency, ask outcomes
and guardrail suppressions.

```bash
METRICS_ENABLED=true           # on by default
METRICS_TOKEN=<a long random value>   # REQUIRED in production
METRICS_EXCLUDE_PATHS=/api/v1/health,/api/v1/metrics
```

In production the settings validator **refuses to boot** with metrics
enabled and no token, because the endpoint reveals traffic shape and
abstention rates to anyone who can reach it. Labels are a closed
vocabulary — never a question, a user or a document id — and the route
label is the template, so a scanner hitting random URLs cannot grow the
series count.

```bash
make observability-up        # Prometheus :9090 + Grafana :3000, provisioned
make observability-down
```

The compose profile is `observability`, so an ordinary `make up` does not
start either container.

### Tracing — optional, off by default

```bash
pip install -e "backend[otel]"
TRACING_ENABLED=true
OTEL_EXPORTER_OTLP_ENDPOINT=http://collector:4318
OTEL_SAMPLE_RATIO=1.0
```

If the OpenTelemetry SDK is not installed the service logs a warning and
runs without tracing; a missing optional dependency must never take the
API down.

**বাংলা।** `/api/v1/metrics` Prometheus-এর জন্য, production-এ `METRICS_TOKEN`
ছাড়া সার্ভিস চালু হবে না। tracing ঐচ্ছিক ও default-এ বন্ধ — SDK না থাকলে
শুধু warning, সার্ভিস বন্ধ হয় না।

### Logs

`LOG_FORMAT=json` emits one object per line with a `request_id`. Every
log line from one request shares that id, including lines emitted deep
inside the reranker.

The formatter **redacts** anything matching a secret-shaped key or value
before writing. A logger is the most common accidental exfiltration path
in a financial application — someone logs a settings object and the
database password lands in a shipped log file forever.

### Audit

```bash
make audit                   # recompute the whole chain
```

Tamper-**evident**, not tamper-proof. A party with database write access
could recompute the chain; preventing that needs an external notary or
write-once storage. Stated plainly, because overstating an audit guarantee
invites reliance the system cannot support.

### Quality as a gate

```bash
EVAL_GATE_ENABLED=true make eval-gate    # exits non-zero below the floor
```

Turns retrieval quality into a build gate rather than a vibe. In CI this
is the difference between knowing the system works and hoping it still does.

---

## 8. Rollback

```bash
fly releases                 # or your platform's equivalent
fly deploy --image <previous>
```

**Migration 0004 can refuse to apply.** It adds `UNIQUE (previous_hash)`
to the audit trail, and it stops with a named list of rows if that trail
already forked — the state two unsynchronised appends used to produce.
That is deliberate: the choice between archiving the old trail and
keeping it unconstrained belongs to whoever owns the records, and
rewriting the hashes so it verifies again is indistinguishable from
tampering.

**বাংলা।** 0004 migration পুরোনো ভাঙা audit trail-এ ইচ্ছে করেই চলে না —
কোন সারিগুলো সমস্যা, সেটা নাম ধরে বলে থেমে যায়।

**Migrations do not auto-roll-back.** If a release included one, decide
explicitly: `make migrate-down` reverses the last revision, and every
migration in this repository has a real `downgrade()` — including
`0002`, whose downgrade truncates over-long values and says so, because a
lossy downgrade that announces itself is better than one that errors.

---

## 9. What is deliberately not here

Stated rather than left for someone to discover.

| Missing | Why | When it would matter |
|---|---|---|
| Horizontal autoscaling config | Platform-specific; the app is stateless apart from Postgres | Sustained traffic |
| A job queue for generation | Generation is synchronous in a worker thread — see [ADR 0004](adr/0004-synchronous-sqlalchemy.md) | Concurrency beyond the threadpool |
| Proxy read timeout for `/ask/stream` | SSE generation is one silent span — the handlers are synchronous, so there is no heartbeat. Set the proxy's read timeout above `LLM_TIMEOUT_SECONDS` (180 s by default) and disable response buffering; the endpoint already sends `X-Accel-Buffering: no`. | Any reverse proxy in front of the API |
| Secret manager integration | Secrets come from the environment, which every platform injects | An organisation with a vault standard |
| OpenTelemetry tracing | Structured logs with correlation ids cover this scale | A multi-service deployment |
| Blue/green or canary | Platform-specific | Zero-downtime requirements |

None of these are hard to add. They are absent because adding
infrastructure a portfolio project does not need would be noise, and
claiming them without having tested them would be worse.
