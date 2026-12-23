# LLM providers — setup for each one

**কোন AI চালাতে কী করতে হবে — ধাপে ধাপে**

Two environment variables decide which model answers questions, and two
more decide which model grades the answers. Nothing else changes.

দুইটা ভেরিয়েবল ঠিক করে কোন মডেল উত্তর দেবে, আর দুইটা ঠিক করে কোন মডেল
সেই উত্তর যাচাই করবে। আর কিছু বদলাতে হয় না।

```ini
# backend/.env
LLM_PROVIDER=ollama      # ollama | gemini | openai | anthropic | echo
LLM_TIER=free            # free | paid  → picks the model name below

JUDGE_PROVIDER=ollama    # blank reuses LLM_PROVIDER
JUDGE_MODEL=qwen2.5:14b  # blank uses the tier default
```

---

## Table of contents

1. [How the two variables resolve a model](#1-how-the-two-variables-resolve-a-model)
2. [Ollama — local, free, offline (default)](#2-ollama--local-free-offline-default)
3. [Google Gemini — free tier](#3-google-gemini--free-tier)
4. [OpenAI — paid](#4-openai--paid)
5. [Anthropic — paid](#5-anthropic--paid)
6. [echo — no model at all](#6-echo--no-model-at-all)
7. [Choosing the judge](#7-choosing-the-judge)
8. [Free tier against paid tier](#8-free-tier-against-paid-tier)
9. [The cost guard](#9-the-cost-guard)
10. [Embedding providers](#10-embedding-providers)
11. [Fallback](#11-fallback)
12. [Which hardware runs the models — CPU, Apple GPU, CUDA](#12-which-hardware-runs-the-models--cpu-apple-gpu-cuda)
13. [Troubleshooting](#13-troubleshooting)

---

## 1. How the two variables resolve a model

`LLM_PROVIDER` picks the adapter. `LLM_TIER` picks which model name is
read for that provider:

| Provider | `LLM_TIER=free` reads | `LLM_TIER=paid` reads |
|---|---|---|
| `ollama` | `OLLAMA_MODEL` | `OLLAMA_MODEL` (local is free either way) |
| `gemini` | `GEMINI_MODEL_FREE` | `GEMINI_MODEL_PAID` |
| `openai` | `OPENAI_MODEL_FREE` | `OPENAI_MODEL_PAID` |
| `anthropic` | `ANTHROPIC_MODEL_FREE` | `ANTHROPIC_MODEL_PAID` |
| `echo` | — | — |

Resolution happens in one place —
[`Settings.model_for()`](../backend/src/config.py) —
so "run the cheap model while tuning, the strong one for the published
numbers" is a one-line change.

**A selected cloud provider without its API key fails at startup**, not on
the first question a user asks. That check is in `config.py`'s
`_provider_credentials_present` validator.

---

## 2. Ollama — local, free, offline (default)

The default, because the evaluation harness is the point of this project
and a harness you hesitate to run costs you the measurements.

### Steps

```bash
# 1. Install
curl -fsSL https://ollama.com/install.sh | sh        # Linux
brew install ollama                                  # macOS

# 2. Start the daemon
ollama serve

# 3. Pull a generator and a judge — a different family for each
ollama pull llama3.1:8b
ollama pull qwen2.5:14b

# 4. Configure
#    backend/.env:
#      LLM_PROVIDER=ollama
#      OLLAMA_MODEL=llama3.1:8b
#      JUDGE_PROVIDER=ollama
#      JUDGE_MODEL=qwen2.5:14b

# 5. Verify
clauselens health
```

`clauselens health` checks that the daemon is reachable **and that the
configured model is actually pulled**. A running daemon without the model
gives a 404 on the first real question, which is a much worse place to
find out.

### Any pulled model works

```bash
ollama list                    # what you have
# then set OLLAMA_MODEL to any of them and restart
```

Tested here: `llama3.1:8b`, `qwen2.5:14b`, `qwen2.5:7b`, `mistral:7b`,
`phi4`, `gemma3:4b`.

| Setting | Why it matters |
|---|---|
| `OLLAMA_KEEP_ALIVE=5m` | Keeps the model resident. Without it an evaluation sweep pays a multi-second load **per question**. |
| `OLLAMA_NUM_CTX=8192` | Must be at least `MAX_CONTEXT_CHARS / 3.5`, or the passages are silently truncated. |

---

## 3. Google Gemini — free tier

```bash
# 1. Get a key: https://aistudio.google.com/apikey
# 2. backend/.env:
#      LLM_PROVIDER=gemini
#      LLM_TIER=free
#      GEMINI_API_KEY=your-key
#      GEMINI_MODEL_FREE=gemini-2.0-flash
# 3. pip install -e ".[cloud]"   # optional — the adapter uses plain HTTP
# 4. clauselens health
```

Free-tier rate limits are real, and an evaluation run is ~84 calls. A 429
is reported with that context rather than as a generic failure.

---

## 4. OpenAI — paid

```bash
# 1. Key: https://platform.openai.com/api-keys
# 2. backend/.env:
#      LLM_PROVIDER=openai
#      LLM_TIER=free                     # "free" here = the cheap model
#      OPENAI_API_KEY=sk-...
#      OPENAI_MODEL_FREE=gpt-4o-mini     # cheap
#      OPENAI_MODEL_PAID=gpt-4o          # strong
# 3. clauselens health
```

`OPENAI_BASE_URL` is configurable, so any OpenAI-compatible endpoint —
vLLM, LM Studio, a gateway, Azure — works without a new adapter.

> On OpenAI and Anthropic, `LLM_TIER=free` does **not** mean free of
> charge. It selects the cheaper model. The cost guard is what actually
> protects the bill.

---

## 5. Anthropic — paid

```bash
# 1. Key: https://console.anthropic.com/settings/keys
# 2. backend/.env:
#      LLM_PROVIDER=anthropic
#      ANTHROPIC_API_KEY=sk-ant-...
#      ANTHROPIC_MODEL_FREE=claude-haiku-5-5
#      ANTHROPIC_MODEL_PAID=claude-opus-5-5
# 3. clauselens health
```

`health` reports only that the key is present. Verifying it would require
a billable call, and a health check must not spend money — the output
says so rather than implying more.

---

## 6. echo — no model at all

```ini
LLM_PROVIDER=echo
```

A real, selectable provider that assembles its answer from the retrieved
passages with correct citation markers and invents nothing. It exists so
that:

- **CI** exercises generation, citation parsing and the guardrails in
  seconds, with no download and no key;
- **a reviewer** cloning the repository sees the system work before
  deciding whether to install 2 GB of torch;
- **the cost guard** has a guaranteed-free fallback.

Its output is obviously not a language model, which is the point: nobody
can mistake it for a measured result.

---

## 7. Choosing the judge

Configured separately **on purpose** — see
[ADR 0005](adr/0005-separate-judge-model.md). A model grading its own
output prefers its own phrasing and shares its own blind spots, which
inflates faithfulness.

| Setup | `judge_is_independent` | Verdict |
|---|---|---|
| gen `llama3.1:8b`, judge `qwen2.5:14b` | ✅ | **Recommended.** Different family, both local, $0. |
| gen `llama3.1:8b`, judge `gemini-2.0-flash` | ✅ | Stronger judge; needs a key, no longer offline. |
| gen and judge both `llama3.1:8b` | ❌ | Works, but the score is optimistic — and the system says so everywhere it appears. |
| `JUDGE_ENABLED=false` | — | Retrieval metrics and the exact citation metrics still run. |

The flag is computed in `config.py` and surfaced on `/health`, in the CLI
report, on the evaluation screen, and stored on every persisted run.

---

## 8. Free tier against paid tier

```ini
LLM_TIER=free    # while tuning — fast, cheap or free
LLM_TIER=paid    # for the numbers you publish
```

A reasonable workflow: tune with `ollama`, and when the configuration is
settled, run `clauselens evaluate --full` once on a stronger model and
publish those numbers with the model named.

Every stored evaluation row records `generator_label` and `judge_label`,
so a number is never quoted without the model that produced it.

---

## 9. The cost guard

The harness is where money disappears. A 51-question full evaluation is
~102 calls; an ablation multiplies that by the configuration count.

```ini
COST_GUARD_ENABLED=true
MAX_SPEND_USD_PER_RUN=1.00     # 0 refuses every paid call
```

The guard **projects spend before the first billable call** and aborts
above the ceiling, so tripping it costs nothing. The projection
deliberately over-estimates — a guard that under-estimates would let
through exactly the run it exists to stop. An unrecognised paid model is
priced pessimistically rather than as free, so a model rename cannot
bypass it.

Local providers report `$0` rather than skipping the report, so the cost
line is always present and always true.

---

## 10. Embedding providers

Separate from the generator, because the embedding model determines the
**stored vector dimension**.

| `EMBEDDING_PROVIDER` | Model | Dim | Cost |
|---|---|---|---|
| `local` | `all-MiniLM-L6-v2` | 384 | Free, offline. Needs `[local]`. |
| `openai` | `text-embedding-3-small` | 1536 | Paid per token |
| `gemini` | `text-embedding-004` | 768 | Free tier |
| `hash` | deterministic | any | **Test only.** No semantic meaning. |

> ⚠️ Changing the embedding model changes the dimension, which invalidates
> every stored vector. `make reindex` migrates and re-embeds.
>
> The store **refuses every query** on a mismatch rather than returning
> numbers. This is the one RAG failure that produces no error at all:
> cosine distance between vectors from two different models returns a
> perfectly ordinary number, so the system would keep answering,
> confidently, from noise.
>
> মডেল বদলালে dimension বদলায়, আর পুরোনো ভেক্টর অর্থহীন হয়ে যায় — কিন্তু
> কোনো error আসে না, শুধু উত্তর ভুল হয়। তাই query আটকে দেওয়া হয়।

---

## 11. Fallback

```ini
LLM_PROVIDER=gemini
LLM_FALLBACK_PROVIDER=ollama
```

If the primary is **unreachable**, the fallback is tried. Useful for a
public demo: cloud primary, local fallback, so an expired key does not
break the deployed site.

Only `LLMUnavailableError` triggers it. A rate limit or a malformed
request would fail identically on the second provider, so retrying those
elsewhere just doubles the latency.

A fallback is logged **loudly**, because an answer produced by a different
model than the one configured must never be a silent substitution.

---

## 12. Which hardware runs the models — CPU, Apple GPU, CUDA

**কোন হার্ডওয়্যারে মডেল চলবে — CPU, Apple GPU, না CUDA**

Three models run in a full ClauseLens query, and they do **not** all live
in the same process. That split is the whole reason there are two settings
instead of one.

একটা প্রশ্নের উত্তর দিতে তিনটা মডেল চলে, কিন্তু সবগুলো একই process-এ নয়।
এই কারণেই একটার বদলে দুইটা setting।

| Model | Runs where | Controlled by | Is it a real choice? |
|---|---|---|---|
| Embedder (`all-MiniLM-L6-v2`) | **inside** the API process, via PyTorch | `TORCH_DEVICE` | **Yes** — direct and absolute |
| Reranker (`ms-marco-MiniLM-L-6-v2`) | **inside** the API process, via PyTorch | `TORCH_DEVICE` | **Yes** — direct and absolute |
| Generator + judge (`llama3.1`, `qwen2.5`) | inside the **Ollama server**, a separate process | `LLM_ACCELERATOR` | **No** — only a preference |

The honest distinction, because it is the one that trips people up: for the
two PyTorch models this project *chooses* the device, because it constructs
them. For the generator it can only *ask*. Ollama is a separate server that
decided which backend it was built against — Metal or CUDA — before
ClauseLens started, and nothing in `.env` can change that. What `.env` can
do is tell Ollama how much to offload, and that is what `LLM_ACCELERATOR`
sends.

সত্যি কথাটা: PyTorch মডেল দুইটার device আমরা **ঠিক করি**, কারণ আমরাই
সেগুলো বানাই। Generator-এর ক্ষেত্রে আমরা শুধু **অনুরোধ** করতে পারি —
Metal না CUDA, সেটা Ollama নিজের build-এই ঠিক করে ফেলেছে।

### Settings

```ini
# backend/.env

# ── In-process PyTorch models: embedder + reranker ──
TORCH_DEVICE=auto             # auto | cpu | mps | cuda | cuda:N
TORCH_THREADS=                # blank = PyTorch decides; set on a shared host
TORCH_RERANK_BATCH_SIZE=      # blank = RERANKER_BATCH_SIZE; raise it on a GPU

# ── Ollama's generator and judge ──
LLM_ACCELERATOR=auto          # auto | gpu | cpu
LLM_GPU_LAYERS=               # exact layer count; overrides LLM_ACCELERATOR
LLM_MAIN_GPU=0                # which GPU in a multi-GPU box (ignored on Mac)
LLM_CPU_THREADS=              # threads for whatever stays on CPU
```

### `TORCH_DEVICE` values

| Value | Meaning | Use it when |
|---|---|---|
| `auto` | Pass no device; sentence-transformers detects | **Default. Leave it here.** |
| `cpu` | Force CPU | Benchmarking a CPU baseline, or a GPU is needed elsewhere |
| `mps` | Apple Metal — M1/M2/M3/**M4**, unified memory | A Mac, when you want it explicit rather than detected |
| `cuda` | First NVIDIA GPU | A CUDA host with one GPU |
| `cuda:1` | A specific NVIDIA GPU | A multi-GPU box where GPU 0 is taken |

Two failure modes are deliberately handled differently, and the difference
matters:

- **A misspelled value stops startup.** `TORCH_DEVICE=gpu` is rejected by
  name — there is no `gpu` backend in PyTorch; Apple's is `mps` and
  NVIDIA's is `cuda`. Falling back to CPU for a *typo* would mean the app
  appears to work on a GPU host while using none of it.
- **An unavailable device degrades to CPU, with a warning in the log.**
  `TORCH_DEVICE=cuda` on this Mac logs the reason and continues on CPU,
  because refusing to start would make one `.env` unusable across a dev
  Mac and a CUDA server — and the whole point of the setting is that the
  same file works on both.

ভুল বানান → boot-এ থামবে। হার্ডওয়্যার নেই → warning দিয়ে CPU-তে চলবে।
দুইটা আলাদা — কারণ একটা লেখার ভুল, আরেকটা মেশিনের বাস্তবতা।

### `LLM_ACCELERATOR` values

| Value | What is sent to Ollama | Effect |
|---|---|---|
| `auto` | **nothing** | Ollama places the model itself — right far more often than a guess |
| `gpu` | `num_gpu: 999` | Offload every layer that fits into VRAM |
| `cpu` | `num_gpu: 0` | Keep the whole model on CPU |

`LLM_GPU_LAYERS=20` overrides the mode and sends `num_gpu: 20`. That is the
setting for a model slightly too large for the VRAM available: most layers
on the GPU, the remainder on CPU. Neither `gpu` nor `cpu` can express that.

### Verify what is ACTUALLY in use

A request is not a result. Ask for `cuda` on a machine without an NVIDIA
driver and the app runs on CPU — so a latency figure quoted from the
*request* describes hardware that never ran. One command reports the
outcome:

```bash
make device-info          # loads the models, so the placement is measured
make device-info-fast     # instant; skips the "Actually on" column
clauselens device-info    # the same command directly
```

On the M4 Pro this project was developed on, with `TORCH_DEVICE=mps`:

```
              In-process models (TORCH_DEVICE)
┃ Model                             ┃ Requested ┃ Resolved ┃ Actually on ┃
│ Embedder · all-MiniLM-L6-v2       │ mps       │ mps      │ mps:0       │
│ Reranker · ms-marco-MiniLM-L-6-v2 │ mps       │ mps      │ mps:0       │
```

Read the **last** column. `Requested` is what `.env` asked for; `Resolved`
is what passed validation; `Actually on` is what the loaded model reports
about itself. When those three disagree, the last one is the truth.

শেষ কলামটাই আসল। প্রথম দুইটা শুধু চাওয়া — তৃতীয়টা বাস্তব।

For the generator, the authoritative answer comes from Ollama itself, which
`device-info` queries via `/api/ps` once a model is resident:

```
                What Ollama reports (authoritative)
┃ Model            ┃   Size ┃ On GPU ┃ Placement  ┃
│ llama3.1:8b      │ 5.6 GB │ 5.6 GB │ 100% GPU   │
```

`100% GPU` means the request was honoured. A split like `60% GPU` means the
model did not fit and Ollama kept the rest on CPU — the signal to lower
`LLM_GPU_LAYERS` or choose a smaller quantisation, rather than wonder why
tokens arrive slowly.

### Does a GPU actually help here?

Measured honestly, for *this* workload: not much, and the reason is
instructive. The embedder and reranker are both 6-layer MiniLM models —
small enough that on a batch of 20 passages the GPU transfer overhead eats
most of the gain. The reranker's 41 ms mean is CPU-bound but already fast.

The generator is where the time goes, and that one is Ollama's, not
PyTorch's — so `LLM_ACCELERATOR` is the setting that moves end-to-end
latency, while `TORCH_DEVICE` mostly matters during a **bulk ingest**,
where thousands of chunks are embedded in one pass and the per-batch
overhead is amortised.

সত্যি কথা: এই ছোট মডেলগুলোতে GPU-র লাভ কম। আসল সময় যায় generator-এ,
আর সেটা Ollama-র হাতে। `TORCH_DEVICE` সবচেয়ে কাজে লাগে bulk ingest-এ।

### In Docker

The shipped image installs the **CPU-only** PyTorch wheel on purpose —
`--index-url https://download.pytorch.org/whl/cpu` — which is what keeps it
at 2.44 GB instead of roughly 5 GB. Inside that container `TORCH_DEVICE`
has one useful value, `cpu` or `auto`, and `device-info` says so plainly:
`CPU-only PyTorch build`.

- **Apple MPS is not reachable from a Linux container at all.** Metal is
  not virtualised; a Mac host runs the GPU path only outside Docker.
- **CUDA in a container** needs a different base image, the NVIDIA
  Container Toolkit, and a GPU wheel. That is a deliberate non-goal here:
  it would quadruple the image for a workload that barely benefits.

Run Ollama on the **host** either way. It then uses the host's Metal or
CUDA directly, and the container reaches it over `OLLAMA_HOST` — which is
why the default compose file points at `host.docker.internal`.

---

## 13. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `Cannot reach Ollama at …` | Daemon not running | `ollama serve` |
| `Model 'x' is not pulled` | Model absent | `ollama pull x` |
| Startup: *provider needs credentials* | Cloud provider, no key | Set the key, or `LLM_PROVIDER=ollama` |
| `429` from Gemini/OpenAI | Free-tier rate limit | Wait, or switch provider |
| Timeout on a large local model | CPU inference is slow | Raise `LLM_TIMEOUT_SECONDS`, or use a smaller model |
| `cost_guard_exceeded` | Paid run over the ceiling | Lower `--limit`, switch to `ollama`, or raise the ceiling deliberately |
| Every answer abstains | `MIN_CONTEXT_SCORE` too high, or the index is empty | `clauselens health`, then `clauselens ingest --reset` |
| Answers cite nothing | A small model ignoring the citation rule | Lower `FINAL_TOP_K`, or use a larger model |
| `embedding_dimension_mismatch` | Embedding model changed | `make reindex` |
| Faithfulness is `0.000` | Judge unreachable | `clauselens health`; or `JUDGE_ENABLED=false` |
