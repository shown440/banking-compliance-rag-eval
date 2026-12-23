# ADR 0006 — Report confidence intervals, p-values and minimum detectable effect

**Status:** Accepted · **Date:** 2026-12-04

## Context

An ablation study produces a table of numbers. The usual presentation is a
point estimate per configuration, with the highest one marked as best.

On a golden set of a few dozen questions that presentation is not
defensible. "MRR 0.71 against 0.68" is indistinguishable from noise until
the uncertainty is known, and declaring a winner on that basis is the
central methodological error in published RAG comparisons.

## Decision

Every reported metric carries its uncertainty, through three additions.

### 1. Bootstrap confidence intervals

Resample the per-question scores with replacement 2,000 times, recompute
the mean, take the 2.5th and 97.5th percentiles. Non-parametric, so it
assumes nothing about the distribution — which matters because retrieval
metrics are visibly not normal: `recall@1` is a pile of zeros and ones,
and MRR is lumpy at 1, 0.5, 0.33.

The seed is fixed. A published interval that moves between runs of the
same data is not a result anyone can check.

### 2. Paired permutation test

Two configurations are evaluated on **the same questions**, so the
observations are paired. Under the null hypothesis the two systems are
interchangeable, meaning each question's pair of scores could equally have
come from either. Flip the sign of each pair's difference at random 5,000
times and count how often the shuffled difference is at least as large as
the observed one. That proportion is the p-value.

Pairing is what buys the power. On 42 questions an unpaired test has
almost no chance of detecting a real 0.05 improvement, because
between-question variance swamps it. The paired test removes that variance
entirely, because each question is compared only with itself.

The p-value is `(count + 1) / (N + 1)`. Without that correction it can come
out as exactly zero, which claims more certainty than N permutations can
support.

Only three metrics are tested — `recall_at_5`, `mrr`, `ndcg_at_5`. Nine
tests at α=0.05 give roughly a 37% chance of at least one false positive;
restricting to the metrics that drive conclusions keeps that inflation
small, and the restriction is declared rather than being a quiet side
effect of what was convenient.

### 3. Minimum detectable effect

```
MDE = (z_{1-α/2} + z_{power}) · sd(differences) / √n
```

This is the addition that makes a null result useful. **"Not significant"
is ambiguous** — it conflates *no effect* with *not enough data*, and those
call for opposite responses. The MDE reports the second quantity directly,
so a row reading

> hybrid improved MRR by +0.012, not significant, and this set could only
> have detected +0.019

says plainly that the experiment was underpowered rather than that the
component is worthless.

Cohen's *d* is reported alongside, because "significant but negligible" is
a real and common outcome that a p-value alone conceals.

## Implementation note

No SciPy. Both procedures are a vectorised loop over a NumPy random
generator — one fewer large dependency, and the arithmetic stays
inspectable. The two normal quantiles are hardcoded constants, and a
caller passing a non-conventional α or power is **warned** rather than
quietly handed the 0.05/0.80 figure.

An earlier version used a conditional that returned the same number on
both branches, which looked like it supported other values and did not.
Ruff flagged it as a useless condition, which is how it was found.

## Consequences

### What this buys

The harness diagnosed its own limitations. On the shipped corpus it
reports, without being asked:

> **The retrieval task on this corpus is SATURATED.** The dense-only
> baseline already places a relevant passage first on 94.8% of questions,
> so no configuration has headroom to demonstrate an advantage, and the
> differences in the table are noise. With 51 questions this set could only
> have detected a difference of about +0.019 or larger; every observed
> delta is smaller than that. The correct conclusion is "not measurable on
> this corpus", NOT "these components are equivalent".

That finding is the most valuable output of the whole study, and a harness
reporting only point estimates would have produced a table of
near-identical numbers with a winner marked and no indication that the
comparison was meaningless.

### What it costs

**The showcase has no headline improvement to advertise.** A fabricated
one would be easy and would be worth less than nothing. Reporting that the
experiment lacks power — and quantifying by how much — is the more
defensible result, and it is the one an interviewer can probe without the
story collapsing.

**A saturated benchmark needs fixing, not reframing.** The honest remedy is
a larger and harder corpus — thousands of chunks with near-duplicate
distractors — and more labelled questions. That is stated as future work
rather than hidden.
