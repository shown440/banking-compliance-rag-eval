# `evaluation/` — offline quality evaluation

**অফলাইন মান যাচাই — অ্যাপ না চালিয়েই**

This directory holds the evaluation **suites**: datasets, metric
configuration, deterministic scorers, runners and generated reports.

একটা নিয়ম, আর সেটাই পুরো ডিরেক্টরির কারণ: **এখান থেকে `src/` import করা
হয়, উল্টোটা কখনো নয়।**

---

## The one rule

> **`evaluation/` imports from `src/`. `src/` never imports from
> `evaluation/`.**

The running application must not depend on a suite that may be absent,
half-written or mid-refactor. Equally, a suite must not re-implement a
metric the application already defines — that is how two parts of one
project end up reporting different numbers for the same name, with both
appearing defensible.

So: the formulas live in [`src/harness/metrics.py`](../backend/src/harness/metrics.py)
and are **imported** here. Nothing in this directory redefines
Recall@k, MRR or nDCG.

| Lives in `src/` | Lives here |
|---|---|
| The metric formulas (`src/harness/`) | Which metrics each suite runs (`config/metrics.yaml`) |
| The contracts (`src/evaluation/schemas.py`) | Pass/fail cut-offs (`config/thresholds.yaml`) |
| The metric registry (`src/evaluation/registry.py`) | Sample→score adaptation (`deterministic/`) |
| Framework adapters, lazily imported | Runners and generated reports |

---

## Layout

```text
evaluation/
├── config/
│   ├── metrics.yaml        which metrics each suite runs
│   └── thresholds.yaml     pass/fail cut-offs, each with its reason
├── datasets/
│   ├── rag/                captured EvaluationSample records (JSONL)
│   ├── golden/             labelled questions, mirrored from data/golden/
│   └── guardrails/         red-team and benign prompts
├── deterministic/
│   ├── retrieval.py        Recall@k · Precision@k · MRR · nDCG · hit rate
│   └── citations.py        citation presence and resolution
├── runners/
│   ├── offline.py          the free suite + the config gate
│   └── report.py           aggregation, rendering, thresholds, artefacts
├── fixtures/
└── reports/                generated, git-ignored
```

---

## Running it

```bash
make eval-config-check     # metrics.yaml and thresholds.yaml vs the registry
make eval-offline SAMPLES=evaluation/datasets/rag/<file>.jsonl
```

`eval-config-check` is the gate worth knowing about. Every metric key in
`metrics.yaml` must exist in the registry, and every threshold must belong
to a suite that actually runs. Without it a typo silently drops a metric
from a published report — the failure mode where a number simply stops
appearing and nobody notices it is gone.

বানান ভুল হলে metric চুপচাপ রিপোর্ট থেকে উধাও হয়ে যেত। এই গেটটাই সেটা
আটকায়।

---

## Two conventions that carry weight

**Unmeasurable is not failed.** A question with no labelled chunks — an
abstention question, where declining is correct — is reported as
unmeasurable, never averaged in as a zero. Averaging those zeros would
make a benchmark look worse the more abstention questions it contained,
which is exactly backwards.

**Inverted metrics compare the other way.** `unsupported_amount_rate` and
`over_abstention_rate` pass when they are *below* their threshold. Getting
that comparison backwards would report a guardrail breach as a pass, so
the direction is handled in one place:
[`runners/report.py`](runners/report.py).

---

## What is deliberately not here

Judged metrics — faithfulness and coverage — cost inference, so they run
from the application's own harness behind the cost guard
(`make eval-full`), not from this directory. A suite that silently spends
money is a suite nobody runs twice.

judged metric-এ inference খরচ হয়, তাই সেগুলো cost guard-এর পেছনে
অ্যাপের harness থেকেই চলে — এখান থেকে নয়।
