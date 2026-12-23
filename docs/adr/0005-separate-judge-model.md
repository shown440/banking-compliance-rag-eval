# ADR 0005 — Configure the evaluation judge separately from the generator

**Status:** Accepted · **Date:** 2026-12-04

## Context

Answer faithfulness — whether the context supports each claim — is scored
with LLM-as-judge. It is the standard approach and it has a well-known
weakness: a model asked to grade its own output prefers its own phrasing
and shares its own blind spots, which inflates the score.

This is the single biggest credibility problem with LLM-as-judge, and most
implementations do not address it at all.

## Decision

**The judge is configured independently of the generator**, through its
own settings block:

```ini
LLM_PROVIDER=ollama
LLM_MODEL=llama3.1:8b        # generation

JUDGE_PROVIDER=ollama
JUDGE_MODEL=qwen2.5:14b      # evaluation — a different model family
JUDGE_TEMPERATURE=0.0
JUDGE_SAMPLES=1              # 3 for a published figure; median taken
```

Three further mitigations:

1. **The judge never sees the expected answer.** It is given only the
   context and the answer. Showing it the ground truth would turn a
   groundedness check into an agreement check with the label.
2. **A claim-by-claim verdict**, not a holistic 1–5 rating. A single score
   invites a vague impression; enumerating claims forces the judge to
   point at evidence for each, and makes the resulting ratio inspectable
   by a human.
3. **`judge_is_independent` is computed and surfaced** — on `/health`, in
   the CLI report, on the evaluation screen, and stored on every persisted
   run. When the judge and generator are the same model, the system says
   so wherever the number appears.

## Alternatives considered

**One model for both.** Rejected: it is the problem.

**A human-labelled faithfulness set.** The gold standard, and genuinely
better. Rejected on cost: it would need re-labelling for every answer the
system produces, which does not scale to an iterative harness. The
exact-arithmetic metrics below are the cheaper substitute.

**No faithfulness metric at all.** Rejected. Hallucination is the central
risk in compliance question answering; declining to measure it because the
measurement is imperfect would be worse than measuring it with a stated
caveat.

## The honest framing

The README and the UI both state this, and it is the reason this ADR
exists:

| Metric | Nature | How much to trust it |
|---|---|---|
| `citation_accuracy` | Set membership against golden labels | **Exact.** No model involved. |
| `citation_presence` | A count | **Exact.** |
| `unsupported_amount_rate` | Decimal comparison against the context | **Exact.** Should be zero. |
| `answer_coverage` | Deterministic substring matching | Exact but paraphrase-blind |
| `faithfulness` | LLM-as-judge | A **relative** signal between configurations, not an absolute truth |

The exact metrics carry the weight. Faithfulness is reported because a
relative signal is still useful for comparing configurations, with its
limitation stated rather than buried.

## Consequences

**Two models resident.** On a local setup that is llama3.1:8b plus
qwen2.5:14b — roughly 14 GB together. Acceptable on a development machine,
and `JUDGE_PROVIDER` can point at a cloud model instead.

**A correct abstention scores 1.0 for faithfulness.** Declining to answer
when the context is thin is perfectly faithful behaviour. Scoring it zero
would punish exactly the conduct this system is built to encourage and
make a cautious configuration look worse than a hallucinating one.

**A provider failure returns NaN, not 0.0.** An unreachable judge is
missing data, not evidence of an unfaithful answer, and the aggregation
ignores NaN rather than averaging it in.

## What was measured

Faithfulness **1.000** across 42 answerable questions, judged by
qwen2.5:14b against answers from llama3.1:8b.

A perfect score deserves suspicion rather than celebration, and the
README says so: the corpus is small, the questions each target a
distinctive provision, and the generator is operating well within its
competence. The number that carries real information is **citation
accuracy 0.866** — which is exact, is below 1.0, and points at a genuine
behaviour worth investigating.
