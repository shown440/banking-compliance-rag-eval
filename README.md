<div align="center">

# ClauseLens

### Banking compliance RAG — with an evaluation harness that tells you when it cannot measure

*Every answer cites its source, or says it does not know.*

[![CI](https://github.com/shown440/banking-compliance-rag-eval/actions/workflows/ci.yml/badge.svg)](https://github.com/shown440/banking-compliance-rag-eval/actions/workflows/ci.yml)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)](https://www.python.org/downloads/)
[![React 18](https://img.shields.io/badge/react-18.3-61dafb.svg)](https://react.dev)
[![Postgres + pgvector](https://img.shields.io/badge/postgres-16%20%2B%20pgvector-336791.svg)](https://github.com/pgvector/pgvector)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow.svg)](LICENSE)
[![Runs at $0](https://img.shields.io/badge/cost-%240%20locally-success.svg)](#runs-at-0)
[![601 tests](https://img.shields.io/badge/tests-601%20passing-success.svg)](#testing)

**[Code navigation](docs/code-navigation.md)** · **[Architecture](docs/architecture.md)** · **[Decisions](docs/adr/)** · **[LLM setup](docs/llm-providers.md)** · **[Deployment](docs/deployment.md)** · **[Build guide](ENGINEERING-GUIDE.md)** · **[Assessment](ENGINEERING-GUIDE.md#9-honest-assessment)** · **[Contributing](CONTRIBUTING.md)**

</div>

---

## Why this exists

Every candidate has a RAG chatbot. Nearly all of them answer "does it
work?" with "it seems to."

This one answers with Recall@k, MRR, nDCG, faithfulness and citation
accuracy against a hand-labelled golden set — and then does the thing
almost no RAG write-up does:

> **It reports that its own ablation study cannot resolve the difference
> between retrieval configurations on this corpus, and quantifies by how
> much it falls short.**

A harness that only ever confirms your design choices is not measuring
anything. The most valuable output of this project is a null result it
was not looking for.

---

## Table of contents

1. [What was measured](#what-was-measured)
2. [The finding that matters most](#the-finding-that-matters-most)
3. [The one-click demonstration](#the-one-click-demonstration)
4. [Screenshots](#screenshots)
5. [Quick start](#quick-start)
6. [What is in here](#what-is-in-here)
7. [The retrieval architecture](#the-retrieval-architecture)
8. [The evaluation harness](#the-evaluation-harness)
9. [Citations, abstention and the figure guardrail](#citations-abstention-and-the-figure-guardrail)
10. [The golden dataset](#the-golden-dataset)
11. [Everything is configurable](#everything-is-configurable)
12. [Frontend](#frontend)
13. [Security](#security)
14. [Testing](#testing)
15. [Runs at $0](#runs-at-0)
16. [Honest limitations](#honest-limitations)
17. [Project structure](#project-structure)
18. [Interview notes](#interview-notes)
19. [Data and scope](#data-and-scope)

---

## What was measured

Reproduce every number below with `make up && make eval` (retrieval, free)
and `make eval-full` (answer quality, local inference). The corpus
ships with the repository, so these are checkable, not claimed.

**Configuration:** hybrid retrieval (dense + BM25, RRF-fused) · cross-encoder
reranking · section-aware chunking · `all-MiniLM-L6-v2` embeddings ·
generator `qwen3:8b` · judge `gemma3:12b` (a different model family) ·
**18 documents, 388 chunks** · **155 labelled questions** (131 answerable,
24 abstention tests) · **$0, fully local**

> **These figures replace an earlier set measured on a 5-document,
> 51-question corpus.** That benchmark was *saturated* — the dense-only
> baseline already ranked a relevant passage first on 94.8% of questions,
> leaving no configuration room to show an advantage. The corpus was
> rebuilt to be discriminative: superseded and superseding circular pairs
> whose every figure differs, overlapping-but-distinct thresholds across
> channels, and two obligations that carry **no** monetary threshold at
> all. Every number below was re-measured on it.
>
> আগের ৫ ডকুমেন্ট / ৫১ প্রশ্নের benchmark **saturated** ছিল — dense-only
> baseline-ই ৯৪.৮% প্রশ্নে সঠিক passage প্রথমে আনত, তাই কোনো configuration
> উন্নতি দেখানোর জায়গাই পেত না। করপাস নতুন করে বানানো হয়েছে যাতে পার্থক্য
> ধরা পড়ে।

### Retrieval

| Metric | Value | 95% CI | What it answers |
|---|---:|:---:|---|
| Recall@1 | **0.709** | [0.634, 0.785] | Was a relevant passage ranked *first*? |
| Recall@3 | 0.873 | [0.818, 0.924] | Within the top 3? |
| **Recall@5** | **0.930** | [0.885, 0.970] | Within the 5 passages the model is given — **this bounds answer quality** |
| Recall@10 | 0.966 | [0.931, 0.992] | The retrieval ceiling |
| Precision@5 | 0.192 | [0.182, 0.202] | Share of the context window that is relevant |
| **MRR** | **0.810** | [0.756, 0.861] | How high the first relevant passage ranks |
| nDCG@5 | 0.835 | [0.783, 0.883] | Ordering quality against the ideal |
| Hit rate | 0.970 | [0.931, 0.992] | Questions with at least one hit |

Latency: 178 ms mean retrieval, p95 225 ms. 0 LLM calls, $0.00 — the
retrieval suite is free and runs on every change.

> Precision@5 of 0.192 is expected, not a failure. Most questions have one
> relevant passage out of five supplied, so the ceiling is around 0.2.

> **Recall@1 0.709 against Recall@10 0.966** is the number that makes the
> harness useful again: a quarter of the questions have their answer
> somewhere in the candidate pool but not at the top. That gap is what a
> reranker, a fusion weight or a chunking change can actually move. On the
> old corpus the same two figures were 0.948 and 0.988, and there was
> nothing left to move.
>
> **Four questions retrieve nothing relevant at all** (Q014, Q064, Q110,
> Q128) and four more place the answer at rank 7–10. Those eight are listed
> by `make eval` under "Questions worth looking at", with the diagnosis
> attached — recall failure and ranking failure have different fixes.

### Answer quality

**Being re-measured on the rebuilt corpus. No figure is stated here until
that run lands.**

The answer-quality numbers this README carried previously were measured on
the 5-document corpus and the 51-question golden set, at
`JUDGE_SAMPLES=1`. The corpus is now 18 documents and the set is 155
questions, so those figures describe a benchmark that no longer exists.
Restating them beside the current retrieval numbers would mix two
measurements in one table, which is the error this whole project argues
against.

The run in progress is `make eval-full` with `JUDGE_SAMPLES=3` and a median
across judge passes, `qwen3:8b` generating and `gemma3:12b` judging. When
it completes, this table returns with: citation accuracy and citation
presence (exact set membership against the golden labels, no model
involved), coverage (exact substring match on the expected figures),
faithfulness (LLM-judged, a relative signal only), correct abstention and
over-abstention across the 24 abstention tests, and the hallucinated-figure
rate, whose target is 0.000 and which is a CI threshold.

> **উত্তরের মান এখনও মাপা হচ্ছে।** আগের সংখ্যাগুলো ৫ ডকুমেন্ট আর ৫১ প্রশ্নের
> benchmark-এ মাপা — সেই benchmark আর নেই। নতুন সংখ্যা না আসা পর্যন্ত এখানে
> কোনো সংখ্যা লেখা হবে না, কারণ দুই আলাদা মাপ একই টেবিলে মেশানোটাই সেই ভুল
> যার বিরুদ্ধে এই প্রজেক্ট।

**One figure can be stated now**, because it comes from the retrieval run
rather than the judge: the shipped configuration abstains on a question
with no supporting passage rather than answering it — the four questions
that retrieve nothing relevant (Q014, Q064, Q110, Q128) are abstentions,
not fabrications.

---

## The finding that matters most

The ablation compares eight configurations on 155 questions. The headline
is no longer *"the benchmark is saturated"* — the rebuilt corpus fixed
that. It is this:

> **The candidate pool depth is the only component whose effect this set
> can resolve.** Cutting the pool to k=3 costs **Recall@5 −0.056**
> (p=0.0062, significant at α=0.05, Cohen's d −0.25). Every other
> component — reranking, BM25 fusion, MMR — moves the metrics by about
> +0.02, and this 131-answerable-question set can only resolve a
> difference of about **0.044 to 0.057**. So those remain *"not
> measurable here"*, **not** *"equivalent"*.

The table below is the measured eight-configuration run. Two further rows —
term expansion and HyDE — were added to the study afterwards and have not
been run yet, so they are not in it; `make ablation` now produces ten.

| Configuration | R@1 | R@5 | MRR | nDCG@5 | ms | Δ R@5 | p | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|:---|
| dense only *(baseline)* | 0.682 | 0.910 | 0.790 | 0.813 | 18 | — | — | — |
| dense + rerank | 0.709 | 0.930 | 0.811 | 0.835 | 235 | +0.020 | 0.4247 | underpowered |
| hybrid (BM25+dense) | 0.663 | 0.919 | 0.780 | 0.806 | 33 | +0.009 | 0.6981 | underpowered |
| **hybrid + rerank** *(shipped)* | 0.709 | 0.930 | 0.810 | 0.835 | 273 | +0.020 | 0.4247 | underpowered |
| hybrid + rerank + MMR | 0.709 | 0.922 | 0.809 | 0.832 | 299 | +0.013 | 0.6949 | underpowered |
| **hybrid + rerank, shallow k=3** | 0.709 | **0.854** | 0.786 | 0.799 | 40 | **−0.056** | **0.0062** | **significant** |
| hybrid + rerank, fixed chunks † | 0.805 | 0.992 | 0.892 | 0.917 | 265 | — | — | document-level |
| hybrid + rerank, recursive † | 0.828 | 0.977 | 0.901 | 0.919 | 294 | — | — | document-level |

† Scored on **document** ids, because changing the chunking strategy changes
every chunk id so chunk-level labels cannot resolve. Both the retrieved list
and the relevant set are projected, making it a strictly easier question —
these rows read higher and are **not** comparable with the ones above.

Regenerate with `make ablation`. The table and its findings are generated
from the measurements, never typed by hand.

**What changed when the corpus got harder.** On the saturated corpus every
p-value was 1.000 and the minimum detectable effect was 0.019 — smaller
than the MDE here, yet nothing was detectable, because every delta was
smaller still. On this corpus the MDE is larger (0.044–0.057, the variance
rose with the difficulty) but one real effect clears it. That is the
difference between a benchmark that cannot answer questions and one that
answers a narrow question well.

**Why this is the right result to publish.** A fabricated improvement would
have been easy. Reporting which single comparison reached significance, and
stating the minimum detectable effect for the ones that did not, is the
defensible version — and it is the one that survives an interviewer probing
it.

**One honest negative.** BM25 fusion scored *below* the dense baseline on
MRR here (0.780 against 0.790, p=0.5229). The single-query demonstration
below still shows the exact-reference failure mode it was added to fix, so
the mechanism is real; what the aggregate says is that on this question mix
the mechanism does not pay for itself. Both facts are reported.

---

## The one-click demonstration

The aggregate cannot resolve the hybrid-retrieval question. A single query
can, and it is reproducible:

```bash
make compare q="Circular 26 of 2019"
```

| Retriever | Rank 1 | Correct? |
|---|---|:--:|
| **Dense only** | Capital Adequacy §1.3 — *about **Circular 19 of 2016*** | ❌ |
| **Lexical only** | KYC §2.5 — the passage that cites Circular 26 of 2019 | ✅ |
| **Hybrid (RRF)** | The correct passage, first | ✅ |

This is the predicted failure mode, caught live. `"Circular 26"` and
`"Circular 19"` sit almost on top of each other in embedding space, because
the semantic distance between two circular numbers is nearly nil. **The
legal distance is total** — one supersedes the other.

The Retrieval Lab screen shows all three rankings side by side, with what
each method uniquely found.

---

## Screenshots

Eleven screens, captured from the running application by
`npm run screenshots` ([`frontend/scripts/capture_screenshots.js`](frontend/scripts/capture_screenshots.js)),
which drives a real browser against a real API and a real indexed corpus —
nothing here is a mockup. Every screen exists in light and dark; the dark
variants are in [`docs/screenshots/`](docs/screenshots/).

A second gallery shows the same screens **role by role**, with every
control numbered: `npm run screenshots:roles` signs in as each of the
four demo accounts, reads the controls that role can actually see out of
the live DOM, and marks them. The images and the recorded inventory are
in [`docs/screenshots/roles/`](docs/screenshots/roles/), and the tables
that read them are in
[ENGINEERING-GUIDE §6.6](ENGINEERING-GUIDE.md#66-every-screen-every-control-role-by-role).

| | |
|---|---|
| **Ask** — a cited answer, with the passages it came from<br>[![Ask](docs/screenshots/03-ask-light.png)](docs/screenshots/03-ask-light.png) | **Retrieval Lab** — dense, lexical and hybrid side by side<br>[![Retrieval Lab](docs/screenshots/04-retrieval-lab-light.png)](docs/screenshots/04-retrieval-lab-light.png) |
| **Evaluation** — retrieval metrics with confidence intervals<br>[![Evaluation](docs/screenshots/06-evaluation-light.png)](docs/screenshots/06-evaluation-light.png) | **Ablation** — the configuration study, with p-values<br>[![Ablation](docs/screenshots/07-ablation-light.png)](docs/screenshots/07-ablation-light.png) |
| **Review queue** — a reviewer promoting a verdict into the golden set<br>[![Review queue](docs/screenshots/09-review-queue-light.png)](docs/screenshots/09-review-queue-light.png) | **Audit** — the hash-chained trail and its verifier<br>[![Audit](docs/screenshots/10-audit-light.png)](docs/screenshots/10-audit-light.png) |

The rest — login, dashboard, corpus, golden set and settings — are in the
same folder, numbered in the order a first-time visitor meets them.

---

## Quick start

```bash
git clone https://github.com/shown440/banking-compliance-rag-eval.git
cd banking-compliance-rag-eval

make install      # venv + backend[local,dev] + npm install
make env          # copies the three .env.example files
make secret       # paste into backend/.env → JWT_SECRET_KEY

make up           # build → postgres → migrate → seed → ingest → validate → api → web
```

`make up` is the whole thing. It builds the images, waits for Postgres,
runs the migrations, seeds the demo accounts, ingests the corpus, validates
every golden label against the live index, and only then starts the API and
the web UI — each gated on the step before it succeeding. When it prints
the URLs, the stack is usable.

`make up` ই সবটুকু — build, migration, seed, ingestion, label validation,
তারপর API আর UI। প্রতিটা ধাপ আগেরটা সফল হলে তবেই চলে।

```
  Web   -> http://localhost:5173     analyst@example.com / ChangeMe#2026
  API   -> http://localhost:8000/docs
```

No LLM is required to start: the retrieval suite, the Retrieval Lab and the
whole evaluation harness run without one. Add generation with
`make up-llm`, which starts a containerised Ollama and pulls the models.

For a host-side workflow instead of containers:

```bash
make install      # venv + backend[local,dev] + npm install
make env          # copies the three .env.example files
make secret       # paste into backend/.env → JWT_SECRET_KEY
make up-db        # postgres + redis only
make api          # http://localhost:8000/docs
make web          # http://localhost:5173
```

### Or with no database at all

```bash
VECTOR_STORE=memory clauselens evaluate
VECTOR_STORE=chroma clauselens ask "What is the cash transaction reporting threshold?"
```

Both exercise the full pipeline. You can measure this system before
installing anything heavy.

### The commands worth running

```bash
make compare q="Circular 26 of 2019"   # the hybrid argument, in one query
make eval                              # retrieval metrics — free, seconds
make ablation                          # the configuration study, with p-values
make golden                            # validate labels against the live index
make audit                             # recompute the audit hash chain
make device-info                       # which hardware each model actually runs on
make eval-full                          # + answer judging (~1 h locally at 155 questions)
make loadtest                          # concurrency: p50/p95/throughput, 100 requests
make audit-deps                        # pip-audit + bandit + npm audit, one command
make observability-up                  # Prometheus + Grafana on the running stack
make screenshots                       # recapture the gallery above from the live app
make screenshots-roles                 # recapture the role-by-role control gallery
```

Two endpoints are easier to see than to describe:

```bash
# Progress as it happens: stages, then the passages, then the checked answer.
curl -N -X POST localhost:8000/api/v1/ask/stream \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"question":"What is the cash transaction reporting threshold?"}'

# A verdict on an answer, which a reviewer can promote into the golden set.
curl -X POST localhost:8000/api/v1/feedback \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"question":"...","verdict":"incomplete","comment":"Missed the second deadline."}'
```

---

## What is in here

| | |
|---|---|
| **Backend** | FastAPI · SQLAlchemy 2 · Postgres 16 + pgvector · Alembic · Redis · Pydantic v2 |
| **Retrieval** | sentence-transformers · rank-bm25 · Postgres FTS · cross-encoder reranking · RRF · MMR |
| **LLM** | Ollama · Gemini · OpenAI · Anthropic · an offline stub — switchable by one env var |
| **Harness** | Metrics from scratch · bootstrap CIs · paired permutation tests · minimum detectable effect · ablation |
| **Frontend** | React 18 (JSX) · Ant Design 5 · Tailwind · TanStack Query 5 · Recharts · Vitest · Playwright |
| **Ops** | Docker (CPU-only torch) · nginx · GitHub Actions (7 jobs) · 70-target Makefile · one CLI |
| **Governance** | JWT + Argon2id · 4 roles · hash-chained audit trail · Redis sliding-window rate limiting · cost guard · 8 ADRs |

---

## The retrieval architecture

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
                           abstention floor? ──yes──▶ decline, with a reason
                                                     │ no
                                                     ▼
                      prompt → answer → parse [Cn] → figure guardrail
```

### Why Reciprocal Rank Fusion, not weighted scores

BM25 scores are unbounded and corpus-dependent; cosine similarities live in
[-1, 1]. Summing them needs normalisation that must be re-tuned whenever the
corpus changes, and the weight becomes a hyperparameter you have to defend.

```
RRF(d) = Σ_i  1 / (k + rank_i(d))        k = 60
```

RRF uses only the **ranks**, which are scale-free. A passage found by both
retrievers accumulates two terms, so agreement between independent methods
is treated as evidence. `k = 60` is the value from the original paper and is
**deliberately not tuned** — tuning it against the same golden set used to
report results would overfit the number this project exists to report
honestly.

→ [ADR 0002](docs/adr/0002-hybrid-retrieval-with-rrf.md)

### Why reranking

A bi-encoder encodes query and document *separately*. A cross-encoder reads
them *together* and scores the pair — far more accurate, far too slow for a
whole corpus. So: retrieve 20 cheaply, rerank those 20, keep 5.

The scarce resource is the model's context window. But the gain is **bounded
by recall**: reranking reorders what retrieval found and can never recover
what it missed. That is why Recall@10 is reported as the ceiling.

### Three chunking strategies, and a heuristic that earned its place

`section` is the default, because a provision is the unit a compliance
officer cites. Detecting provisions by pattern alone produced two false
positives on real text, both harmful, both now regression-tested:

1. **An ordered list inside a provision** — `1. approval by senior
   management;` matched the pattern, severing an enumeration from the stem
   that gives it meaning.
2. **A cross-reference at the start of a line** — `section 4.3 shall be
   liable…` filed a penalty clause under the wrong section, producing a
   **citation that is wrong in a way a reader trusts**.

→ [ADR 0003](docs/adr/0003-three-chunking-strategies.md)

---

## The evaluation harness

Two modes, and the distinction is the most useful operational fact here:

| Mode | Cost | When |
|---|---|---|
| `retrieval_only` | **Free.** No LLM. | Constantly, while tuning. Retrieval is the ceiling on answer quality. |
| `full` | One or two LLM calls per question | Before publishing a number. |

### What it reports that most harnesses do not

**A confidence interval on every metric.** 2,000 bootstrap resamples, fixed
seed. A point estimate on 42 questions is not a result — "0.71 against 0.68"
is indistinguishable from noise until the intervals are known.

**A paired significance test.** Configurations are evaluated on the *same*
questions, so the observations are paired and between-question variance is
removed. The p-value is `(count+1)/(N+1)`, so it can never be exactly zero —
5,000 permutations cannot support that claim.

**A minimum detectable effect.** This is the addition that makes a null
result useful. "Not significant" conflates *no effect* with *not enough
data*, and those call for opposite responses:

> hybrid improved MRR by +0.012, not significant, and this set could only
> have detected +0.019

**A saturation check.** When the baseline is already near-perfect, the
harness says so instead of marking a winner in a table of noise.

**A per-question diagnosis**, in words:

```
Q014  RR 0.33  R@5 0.50  relevant passage retrieved at rank 3 — ordering could improve
Q041  RR 0.00  R@5 0.00  relevant passage never retrieved — fix recall before anything else
Q035  —        —         correct abstention (unanswerable by design)
```

Each phrase maps to a different fix. An aggregate says the system is weak;
this says which questions made it weak, and why.

→ [ADR 0006](docs/adr/0006-statistical-significance-in-the-harness.md)

### The judge is a different model

A model grading its own output prefers its own phrasing and shares its own
blind spots. The judge is configured separately (`JUDGE_MODEL=qwen2.5:14b`
against a `llama3.1:8b` generator), is shown the context and the answer but
**never the expected answer**, and must return a claim-by-claim verdict
rather than a holistic rating.

`judge_is_independent` is computed and surfaced on `/health`, in the CLI, in
the UI, and stored on every persisted run. When it is false, the system says
so wherever the number appears.

→ [ADR 0005](docs/adr/0005-separate-judge-model.md)

---

## Citations, abstention and the figure guardrail

Three guarantees, each because its absence is a specific failure.

**1. A citation resolves to a passage the model was actually shown.**
Markers are parsed back to the supplied passages. A marker pointing outside
that set — a model writing `[C9]` when five were given — is **dropped**. A
fabricated citation is worse than none, because it looks verifiable.

**2. The system can decline.** If nothing clears the relevance floor it
abstains *before* paying for inference, with a typed reason. 24 of the 155
golden questions are unanswerable by design, and the hardest asks about a
circular the corpus **references but does not contain** — so retrieval
returns apparently-relevant context and the system must decline anyway. It
does:

```
$ clauselens ask "What penalties were set out in Circular 19 of 2016?"

╭─────────────── Abstained · ollama:llama3.1:8b ────────────────╮
│ The question asks about penalties in Circular 19 of 2016, but │
│ the passages do not mention any penalties related to it       │
╰───────────────────────────────────────────────────────────────╯
```

**3. Monetary figures are checked against the context.** Every amount in the
answer is extracted and compared with the amounts in the retrieved passages,
as normalised `Decimal` values — so `"10 lakh"`, `"BDT 10,00,000"` and
`"1000000"` are recognised as the same figure and the check cannot be
defeated by formatting. A figure present in the answer but absent from its
evidence is a **hallucinated threshold**, which in a compliance answer is
the most damaging error possible because it is precisely the part a reader
acts on.

Measured rate: **0.000**.

---

## The golden dataset

[`data/golden/questions.jsonl`](data/golden/questions.jsonl) — 155
hand-labelled questions. The most valuable artefact here and the least
glamorous: every metric depends on these labels being right.

Every label was verified against the live index before being committed:
`clauselens golden validate` resolves all 155 against the 388 ingested
chunks, and each expected figure was checked to occur in the passage its
label names. A label that cannot be verified does not score the system —
it silently mis-scores it.

| | |
|---|---|
| Answerable | 131 |
| Abstention tests | 24 (15%) |
| Categories | threshold · deadline · definition · procedure · ratio · retention · penalty · out_of_scope |
| Multi-chunk answers | 6 |
| Spanning two documents | 2 |
| Deliberately confusable | `BDT 20,00,000` is the agent banking monthly cap **and** the MFS Tier 3 monthly cap; `BDT 2,00,000` is the agent per-transaction cap, the MFS Tier 3 per-transaction cap **and** the occasional-transaction due diligence threshold; `10 years` is four different retention periods and `seven years` a fifth |

### Chunk ids are strategy-specific — and that is the trap

```
1dfd4f8bf404 : s 0019
└─ doc id      │ └─ ordinal
   (filename   └─ strategy: s=section, f=fixed, r=recursive
    hash)
```

Changing the chunking strategy changes every id. Labels stop resolving,
recall silently collapses toward zero, and the natural conclusion is that
the retriever regressed. **It did not — the labels did.**

This is the single most common evaluation bug in RAG work. The harness
detects it and names the cause:

```bash
$ clauselens golden validate
✗ 36 chunk reference(s) do not resolve — retrieval metrics are UNDERSTATED
  The usual cause is a chunking-strategy change: chunk ids are
  strategy-specific. Current strategy: 'section'.
```

It runs in CI.

---

## Everything is configurable

Three `.env` files, each owned by the thing it configures. **180 backend
variables in 20 documented sections, 58 frontend variables** — and
[`scripts/check_env_docs.py`](scripts/check_env_docs.py) asserts in CI that
every documented variable exists in the settings model and every settings
field is documented. Currently 180/180 and 58/58.

### Rebrand with one edit

```ini
# frontend/.env
VITE_APP_NAME=ClauseLens
VITE_BRAND_PRIMARY="#0F766E"   # quoted: an unquoted # starts a comment
VITE_BRAND_LOGO_GLYPH=CL
VITE_ORG_NAME=Demo Financial Institution
```

Those values flow into Ant Design's theme tokens, CSS custom properties that
Tailwind's theme references, the `<title>`, the favicon (drawn as an inline
SVG), the sidebar, the login page and the footer. Nothing is hardcoded.

### Switch the AI with one variable

```ini
LLM_PROVIDER=ollama      # ollama | gemini | openai | anthropic | echo
LLM_TIER=free            # free | paid → selects the model name
JUDGE_PROVIDER=ollama    # blank reuses LLM_PROVIDER
JUDGE_MODEL=qwen2.5:14b  # a different family, so it is not self-grading
```

A selected cloud provider without its key **fails at startup**, not on the
first question a user asks.

→ [docs/llm-providers.md](docs/llm-providers.md) has the setup steps for each.

### Pick the hardware: CPU, Apple GPU, or CUDA

Three models run in one query and they do not share a process, so there are
two settings — and only one of them is a real choice.

```ini
TORCH_DEVICE=auto        # auto | cpu | mps | cuda | cuda:N  → embedder + reranker
LLM_ACCELERATOR=auto     # auto | gpu | cpu                  → Ollama's generator
LLM_GPU_LAYERS=          # exact layer count; overrides the mode above
```

`TORCH_DEVICE` is absolute: the embedder and reranker are constructed here,
so the device is chosen, not requested. `mps` is Apple Metal (M1–**M4**),
`cuda` is NVIDIA. `LLM_ACCELERATOR` is a **preference** — Ollama is a
separate server whose Metal-or-CUDA build was fixed before this app
started; what can be sent is how much to offload.

A typo and a missing GPU are treated differently on purpose.
`TORCH_DEVICE=gpu` **fails at startup** — PyTorch has no `gpu` backend, and
degrading a typo to CPU would mean the app appears to use a GPU it never
touched. `TORCH_DEVICE=cuda` on a Mac **warns and continues on CPU**,
because one `.env` has to work on a dev Mac and a CUDA server both.

```bash
make device-info     # what is ACTUALLY in use, not what was asked for
```

```
┃ Model                             ┃ Requested ┃ Resolved ┃ Actually on ┃
│ Embedder · all-MiniLM-L6-v2       │ mps       │ mps      │ mps:0       │
```

Read the last column — it is what the loaded model reports about itself.
For the generator the command asks Ollama's `/api/ps` directly, so a split
placement (`60% GPU`) is visible rather than merely slow.

**The honest result: a GPU buys little here.** Both PyTorch models are
6-layer MiniLMs — transfer overhead on a 20-passage batch eats most of the
gain, and the reranker's 41 ms mean is already fast. Latency is dominated
by the generator, which is Ollama's process. `TORCH_DEVICE` earns its keep
during a bulk ingest, where thousands of chunks amortise the overhead.

> In Docker the answer is CPU: the image installs the CPU-only PyTorch
> wheel deliberately (2.44 GB instead of ~5 GB), Metal is not virtualised
> at all, and CUDA would need a different base image. Run Ollama on the
> **host** and the container reaches it over `OLLAMA_HOST`.

→ [docs/llm-providers.md §12](docs/llm-providers.md) covers every value.

### The cost guard

```ini
COST_GUARD_ENABLED=true
MAX_SPEND_USD_PER_RUN=1.00     # 0 refuses every paid call
```

A 155-question full evaluation is ~155 generations plus 393 judge calls at
`JUDGE_SAMPLES=3`; an ablation multiplies the retrieval side of that.
The guard **projects spend before the first billable call** and aborts above
the ceiling, so tripping it costs nothing. The projection deliberately
over-estimates, and an unrecognised paid model is priced pessimistically
rather than as free — a model rename cannot bypass it.

---

## Frontend

React 18 in **JSX with JSDoc** (no TypeScript), Ant Design 5 for components,
Tailwind for layout, TanStack Query 5 for server state, feature-sliced
directories, every screen lazily loaded.

| Screen | What it is for |
|---|---|
| **Ask** | Answer, citations, and the passages behind them, with each pipeline stage reported as it happens. Abstention shown as a result, not an error. A verdict control turns a wrong answer into evaluation data. |
| **Retrieval Lab** | Three rankings side by side, with what each retriever uniquely found. The debugging surface. |
| **Corpus** | Documents, ingestion, upload, and a chunk browser with copyable ids — because a mistyped label fails silently. |
| **Golden Set** | Label editor with live validation against the index. |
| **Evaluation** | Metric cards with confidence intervals, Recall@5 by category, per-question diagnosis, run history. |
| **Ablation** | Configuration comparison, significance table with minimum detectable effect, generated findings. |
| **Answer Feedback** | The review queue: a reader's verdict on an answer, and the reviewer's decision to promote it into the golden set or dismiss it. Reviewer and above. |
| **Audit Trail** | Hash-chained events and a chain verifier. |
| **Configuration** | The exact active settings, read-only. |

**One capability has no screen:** creating users and changing roles. The
endpoints exist and are admin-only, but an administrator uses the API or
`clauselens users`, not the browser. Everything else the API can do is
reachable from these screens — checked by walking all ten as each of the
four roles, which is also how the two access defects in
[`ENGINEERING-GUIDE.md` §9.8](ENGINEERING-GUIDE.md#98-every-defect-found-during-the-build)
were found.

### Accessibility is measured, not asserted

```bash
cd frontend && npm run test:e2e   # includes the axe audit
```

`@axe-core/playwright` runs the WCAG 2.1 A/AA rule set over the login page
and four signed-in screens on every CI run, and a keyboard-only spec
completes the Ask form without a mouse. Writing that audit found seven
real defects, all now fixed and listed in
[`ENGINEERING-GUIDE.md` §9.8](ENGINEERING-GUIDE.md#98-every-defect-found-during-the-build):
the brand teal failed AA at 3.74:1 (it is now teal-700, 5.47:1), Ant
Design's preset tag colours reach only 3.37:1 (every status tag now comes
from one component whose pairs measure 8:1 or better), and the rest were
unlabelled filter controls, unlabelled switches, a table that could not be
scrolled by keyboard, and an in-text link distinguished by hue alone. All
ten screens audit clean.

**অ্যাক্সেসিবিলিটি দাবি নয়, মাপা।** প্রতি CI run-এ axe দিয়ে WCAG 2.1 A/AA
যাচাই হয়; সেটা লিখতে গিয়েই সাতটা আসল সমস্যা ধরা পড়ে — brand রঙের contrast
3.74:1 ছিল, antd-এর tag রঙ 3.37:1, কিছু control-এর label ছিল না। সব ঠিক করা
হয়েছে, দশটা স্ক্রিনই এখন পরিষ্কার।

### The chart palette was validated, not chosen

```bash
cd frontend
node scripts/validate_palette.js "#0D9488,#9333EA,#D97706" --mode light
node scripts/validate_palette.js "#0D9488,#9333EA,#D97706" --mode dark --surface "#0f172a"
# → All 6 checks pass, both modes
```

Six checks, measured by [`scripts/validate_palette.js`](frontend/scripts/validate_palette.js)
(OKLab, no dependencies, non-zero exit on failure): lightness band, chroma
floor, deutan separation, tritan separation, normal-vision separation, and
contrast against the surface. The palette's worst adjacent pair is teal
against violet — **ΔE 14.5 deutan, 17.1 tritan** — and the closest pair in
normal vision is teal against amber at **ΔE 24.3**, against floors of 8 and
15. Substituting the brand indigo `#6366F1` for the violet also passes, but
its deutan separation drops to **11.5**, which is why the chart palette is
not simply the three brand colours.

Every chart has a legend, direct labels, a hover tooltip and a table view
beneath it, so identity never depends on colour.

---

## Security

| Concern | Measure |
|---|---|
| Passwords | Argon2id, parameters from config, transparent upgrade on login |
| Access token | 15 min, **memory only** — never `localStorage` |
| Refresh token | HttpOnly cookie, server-side `jti`, rotation with **reuse detection** |
| Reuse detected | The whole token family is revoked — correct for a leaked credential |
| Account enumeration | Uniform message **and** uniform timing (a decoy hash is verified on an unknown email) |
| Authorisation | Ordered roles, server-enforced; the frontend guard is UX only |
| Audit | Append-only, hash-chained; the verifier checks content **and linkage**. Appends are serialised by a transaction advisory lock, and `previous_hash` is UNIQUE, so two simultaneous writers cannot fork the trail |
| Path traversal | Ingest paths containment-checked against `CORPUS_DIR` |
| Malformed `X-Forwarded-For` | Validated as an IP or discarded — it reaches an `inet` column and is attacker-controlled |
| Secrets in logs | The formatter redacts secret-shaped keys and values |
| Production boot | **Refuses to start** on placeholder credentials or with `/docs` public |
| Metrics endpoint | `/metrics` carries no question text, user identity or document id; in production it refuses to boot unless `METRICS_TOKEN` is set |
| Dependencies and source | Every push runs **pip-audit, bandit, `npm audit` and Trivy**; the policy, the thresholds and the three accepted findings are in [SECURITY.md](SECURITY.md) |

### Four bugs found by writing the tests

Worth listing, because the tests earning their keep is the point:

1. **The audit chain verifier did not detect deletion.** It recomputed each
   row's own hash but never checked that a row's `previous_hash` matched the
   *actual* preceding row. A row removed from the middle of the trail left a
   sequence where every row was internally consistent. Deletion is precisely
   the tampering an audit trail exists to detect. → linkage check added.
2. **Every login request failed.** `UserResponse.id` was typed `str` while
   the ORM yields a `UUID`, and pydantic v2 does not coerce. Found the first
   time the endpoint actually ran, in an integration test.
3. **A malformed `X-Forwarded-For` was a denial of service on
   authentication.** The header is client-controlled and reaches a Postgres
   `inet` column; garbage made the audit INSERT fail, rolling back the login
   it was recording. → validated and normalised at the boundary.
4. **The embedding cache never persisted.** `np.save` appends `.npy` to any
   path not already ending in it, so writing `x.npy.tmp` produced
   `x.npy.tmp.npy` and the atomic rename failed every time — silently,
   because a cache miss is not an error.

---

## Testing

```bash
make test              # 442 backend unit tests — no DB, no model, no network
make test-integration  #  50 API tests against a live Postgres
make test-web          #  94 frontend tests
make verify            # format + lint + types + test + env + docs + build
make test-e2e                     # 15 Playwright specs against `make up`
```

**601 tests.** The unit suite runs in about 8 seconds because it selects
two real, lightweight providers — `EMBEDDING_PROVIDER=hash` and
`LLM_PROVIDER=echo`. Both ship in the application, so CI exercises the actual
code paths rather than mocks of them.

Coverage is **71%** over the unit and integration suites together, and 56%
from the unit suite alone — the difference is the routers, which only an
integration test reaches. The adapters most likely to break on a dependency
upgrade are covered deliberately: the Ollama client at 89%, the cloud
provider adapters at 63%, the answer cache at 69%.

The end-to-end specs are not yet a CI job, and this README does not claim
they are. They run against a live `make up` stack.

The metric tests assert hand-computed values. nDCG for one relevant passage
at rank 2 must equal `1/log₂3`, and the test asserts that to nine
significant figures — if a metric is wrong, every number in this README is
wrong.

---

## Runs at $0

| Component | Cost |
|---|---|
| Embeddings — `all-MiniLM-L6-v2` (80 MB, CPU) | $0 |
| Reranking — `ms-marco-MiniLM-L-6-v2` (90 MB, CPU) | $0 |
| Generation — Ollama `llama3.1:8b` | $0 |
| Judging — Ollama `qwen2.5:14b` | $0 |
| Vector store — Postgres + pgvector | $0 |

Every number in this README was produced at zero cost. Embeddings are cached
on disk by `sha256(model + text)`, so re-running the ablation re-embeds
nothing — 388 of 388 vectors reused on the second run.

`/health` reports `is_zero_cost`, so a deployment states whether it can bill
anyone.

---

## Honest limitations

Stated here rather than buried, because these are the questions a reviewer
should ask.

**The benchmark is only partly powered.** The saturation that made the
first version of this benchmark useless is fixed — the baseline fell from
Recall@1 0.948 to 0.682 and one ablation comparison now reaches
significance. But 131 answerable questions still only resolve a difference
of about 0.044–0.057, and reranking and BM25 fusion each move the metrics
by roughly 0.02. Those components remain unresolved. The fix is more
labelled questions, not a reframing of these numbers.

**The corpus is synthetic.** Eighteen fabricated documents, 388 chunks,
watermarked at seven layers from the file header to the UI banner. It was
built to be *hard in the specific way regulatory text is hard* — a
superseded circular beside the one that replaced it with every figure
changed, four different "transaction limits" that belong to four different
channels, and two obligations with no monetary threshold at all, which is
the trap that invites a model to borrow a figure from elsewhere. It is
still not messy in the way real regulation is messy: no OCR noise, no
tables split across pages, no inconsistent numbering.

**Faithfulness is LLM-judged.** A relative signal, not truth, even with an
independent judge. Citation accuracy, citation presence and the
hallucinated-figure rate are exact arithmetic, and they carry the weight.
All of them are being re-measured on the rebuilt corpus, and none is stated
in this README until that run lands.

**Coverage is substring matching.** Deterministic, free, reproducible — and
paraphrase-blind. Mitigated by writing golden points as the exact figures a
correct answer must contain.

**BM25 is rebuilt in memory on every ingestion.** Fine for thousands of
chunks, untenable for millions. `SPARSE_RETRIEVER=postgres_fts` is the path
that scales and is implemented.

**Streamed answers show stages, not unvalidated text, by default.** `POST
/ask/stream` reports each pipeline step and sends the retrieved passages as
soon as retrieval finishes, which is most of the perceived speed. Streaming
the draft answer token by token is available (`STREAM_ANSWER_TOKENS=true`)
and off by default: nothing in an answer can be validated until it is
complete — citation markers cannot be resolved and a monetary figure cannot
be checked against the context — and in a compliance tool the unverified
part is exactly the part a reader acts on. When it is on, the draft is
labelled as unverified in the UI and replaced by the checked answer.

**The audit trail is tamper-evident, not tamper-proof.** Database write
access could recompute the chain. Preventing that needs an external notary
or write-once storage.

**Concurrency is bounded by the threadpool, and it is measured.** Retrieval
throughput saturates at about **17 requests per second** — beyond ten
concurrent callers latency grows without any gain in capacity (`make
loadtest`; the table is in
[ENGINEERING-GUIDE.md §8.6](ENGINEERING-GUIDE.md#86-concurrency--what-happens-when-people-ask-at-the-same-time)).
Generation holds a worker thread for seconds, which is why the load test
excludes it. A job queue is the right architecture at that scale.

**This is a portfolio project**, not a deployed production system.

---

## Project structure

```
├── backend/
│   ├── src/             THE application package — one, not nested
│   │   ├── config.py    the only module that reads os.environ
│   │   ├── database.py · exceptions.py · middleware.py · main.py · cli.py
│   │   ├── common/      money · clock · hashing · logging · schemas/base
│   │   ├── auth/        router · security (passwords) · tokens (JWT)
│   │   │                dependencies — the Require* guards, reused
│   │   ├── rag/         extraction · semantic/chunks · retrieval/
│   │   │                generation/ · ingestion · service · routes
│   │   ├── harness/     metrics · stats · judge · golden · runner · ablation
│   │   │                evaluation reachable over HTTP, as a feature
│   │   ├── evaluation/  the metric contracts: schemas · registry · adapters/
│   │   ├── guardrails/  validators/ — monetary_figures is a CI gate
│   │   ├── llm/         embeddings · reranker · client · cost · prompts/
│   │   ├── providers/   llm/ (5 providers) · vector_store/ (3 adapters)
│   │   ├── audit/       chain (hash-chained) · service · router
│   │   ├── corpus/ meta/ execution/   routers, and the thread offload
│   │   └── api/v1/router.py   the ONE place routers are mounted
│   ├── alembic/         4 migrations, every one reversible
│   └── tests/           330 tests, mirroring src/ directory for directory
├── evaluation/          OFFLINE suites. Imports src/, never the reverse.
│   ├── config/          metrics.yaml · thresholds.yaml
│   ├── deterministic/   retrieval · citations
│   └── runners/         offline · report
├── frontend/
│   └── src/
│       ├── app/         providers · layouts · routes
│       ├── lib/         api-client (the only token holder) · query-client
│       ├── shared/      config (the only env reader) · charts (validated palette)
│       ├── components/  QueryState · RoleGuard · PassageCard · MetricCard …
│       ├── utils/       currency · metrics · format · validators
│       └── features/    one directory per screen, each with services/
├── data/
│   ├── corpus/          18 SYNTHETIC documents, watermarked · 388 chunks
│   └── golden/          155 hand-labelled questions (24 abstention tests)
├── docs/
│   ├── standards/       the seven standards this code is held to
│   ├── adr/             8 decisions, each with its cost
│   └── code-navigation · architecture · llm-providers · deployment
├── infra/               postgres init · fly.toml
├── scripts/             check_env_docs.py · check_doc_links.py ·
│                     check_build_context.py (all in CI) · loadtest.py
└── Makefile             72 targets
```

---

## Interview notes

### The 40-second version

> "I built a compliance RAG system, but the part I'd point you to is the
> evaluation harness — because it told me my own benchmark was broken. I
> hand-labelled questions, implemented Recall@k, MRR and nDCG from scratch,
> added bootstrap intervals and a paired permutation test, and the result
> was that no retrieval configuration differed significantly. The harness
> also reports a minimum detectable effect, and that is what diagnosed it:
> the dense-only baseline was already at Recall@1 0.948, so there was no
> headroom to measure. The answer was not a better test — it was a harder
> corpus. I rebuilt it to 18 documents and 155 labelled questions, designed
> around the way regulatory text is actually hard: a superseded circular
> next to the one that replaced it with every figure changed, thresholds
> that look interchangeable but belong to different channels, and two
> obligations with no threshold at all. The baseline fell to 0.682, and one
> comparison — candidate pool depth — now clears significance at p=0.006.
> Reranking and BM25 fusion still do not, and I say so, with the effect
> size the set could have resolved."

### Likely follow-ups

| Question | Answer |
|---|---|
| *Why RRF, not weighted fusion?* | BM25 scores and cosine similarities are on incomparable scales, so a weighted sum needs corpus-specific normalisation you must re-tune whenever the corpus changes. RRF uses only ranks, which are scale-free. One fewer hyperparameter to defend. |
| *Only one of your comparisons is significant. Isn't that a failed study?* | It is a study that reports what its test set can and cannot resolve. Candidate-pool depth clears significance (ΔRecall@5 −0.056, p=0.006); reranking and BM25 fusion move the metrics by about 0.02 against a minimum detectable effect of 0.044–0.057, so they do not. The fix is roughly 400 labelled questions, and I'd rather state the power gap than dress noise as a finding. |
| *Would you defend an LLM-judged faithfulness score?* | Not as an absolute. The judge is a different model family and never sees the expected answer, which is the cheapest available mitigation, but it still shares blind spots with the generator. The number I defend is citation accuracy — exact set membership, no model involved. Both are being re-measured on the rebuilt corpus, and I would rather show you a blank row than last month's benchmark's figure. |
| *Why Postgres over a dedicated vector DB?* | At this scale pgvector's HNSW is competitive, and one database gives one transaction boundary, one backup and one place to audit. A chunk cannot be in the lexical index and missing from the vector index, because they're columns of the same row. I kept the Protocol with three adapters so the swap is demonstrable. |
| *Where would this break at scale?* | BM25 is rebuilt in memory per ingestion — `postgres_fts` is the path past that. Rate limiting is a Redis sliding window, so replicas share one budget. Generation holds a worker thread, so it needs a queue. And the golden set has to grow with the corpus, which is the maintenance cost nobody budgets for. |
| *What did writing the tests find?* | Thirty-four bugs across the build, twenty-four of them silent. The one I'd lead with: the audit chain verifier didn't detect a deleted row. It checked each row's own hash but not the linkage to its predecessor, so removing a row from the middle left a sequence where every row was individually valid. Deletion is exactly what an audit trail exists to catch. |

### Honesty rules this repository follows

| ❌ Never | ✅ Instead |
|---|---|
| "95% accuracy" | "Recall@5 0.988 [0.964, 1.000] on 42 answerable questions — script and corpus included" |
| "Hybrid retrieval improved results" | "+0.012 MRR, not significant; this set could only detect +0.019" |
| "Trained on bank documents" | "Eighteen synthetic documents, watermarked; no real or internal material" |
| "Production RAG system" | "Portfolio project with a measurable evaluation harness" |

---

## Data and scope

The corpus in [`data/corpus/`](data/corpus/) is **entirely fabricated**.
Every threshold, deadline, penalty and section number is invented. The
documents imitate the *structure* of published regulation — numbered
provisions, defined terms, circular references — because that structure is
what the retrieval design responds to.

**No proprietary, internal, customer or employer material appears anywhere
in this repository.**

Fabricated text being mistaken for real regulation is the one failure this
project must not permit, so it is prevented structurally rather than by
anyone remembering: a banner in each file's first lines, `is_synthetic`
detection at load, a database column, an API field, a UI banner on every
screen that can show an answer, a line in the system prompt, and
`synthetic_corpus: true` on `/health`.

To use real documents: `clauselens fetch-corpus` names the publishers
(BFIU, Bangladesh Bank, BIS, FATF, EBA, ECB) and the rules — use only
published documents, check each publisher's terms before redistributing,
prefer linking to committing. It deliberately downloads nothing.

→ [ADR 0007](docs/adr/0007-synthetic-corpus.md)

---

## License

MIT — see [LICENSE](LICENSE).

## Author

**MD Shifullah** — Senior Software Engineer, R&D & Data Science

[GitHub](https://github.com/shown440) · [LinkedIn](https://www.linkedin.com/in/shown440/)
