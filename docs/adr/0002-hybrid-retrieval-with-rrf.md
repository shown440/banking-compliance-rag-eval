# ADR 0002 — Hybrid retrieval fused by Reciprocal Rank Fusion

**Status:** Accepted · **Date:** 2026-12-04

## Context

The corpus is regulatory text: numbered provisions, defined terms,
monetary thresholds, and references between circulars.

Dense embedding retrieval has a specific and severe failure mode on this
material:

> `"Circular 26 of 2019"` and `"Circular 24 of 2018"` sit almost on top of
> each other in embedding space, because the semantic distance between two
> circular numbers is nearly nil. The **legal** distance is total — one
> supersedes the other.

Lexical retrieval matches those exactly but has no notion of synonymy: a
query for "cash reporting duty" misses a passage phrased "obligation to
report currency transactions".

## Decision

**Run both retrievers and fuse their rankings with Reciprocal Rank
Fusion.**

```
RRF(d) = Σ_i  1 / (k + rank_i(d))        k = 60
```

Two sparse retrievers are implemented behind one interface:

| `SPARSE_RETRIEVER` | Implementation | When |
|---|---|---|
| `bm25` | `rank-bm25`, in-process | Default. Thousands of chunks. |
| `postgres_fts` | GIN index over a generated `tsvector`, `ts_rank_cd` | The path that scales past millions. |

## Alternatives considered

**Weighted score averaging**, `α · dense + (1−α) · sparse`. Rejected.
BM25 scores are unbounded and corpus-dependent; cosine similarities live
in [-1, 1]. Summing them requires normalisation that must be re-tuned
whenever the corpus changes, and α becomes a hyperparameter that has to be
defended. RRF consumes only the **ranks**, which are scale-free, so there
is one fewer tunable number and no corpus-specific calibration.

**Dense only.** Rejected: it is the failure above.

**Lexical only.** Rejected: no paraphrase matching.

**A learned fusion model.** Rejected as unjustifiable here. It would need
training data this project does not have, and it would make the ranking
unexplainable — in a compliance tool, being able to say *why* a passage was
retrieved has independent value.

## Why k = 60

The value from Cormack, Clarke & Buettcher (2009), where RRF was
introduced. **Deliberately not tuned.** Tuning it against the same golden
set used to report results would overfit the number this project exists to
report honestly. It is documented as a default rather than presented as an
optimum.

## Consequences

### What this buys

**Agreement between independent methods is treated as evidence.** A
passage found by both retrievers accumulates two reciprocal-rank terms, so
it outranks one found by a single retriever at a comparable position.

**Full provenance.** Every result keeps each retriever's rank and score,
plus a `found_by` field. This is what makes the Retrieval Lab able to
distinguish three failures that look identical from outside:

```
never retrieved          → corpus, chunking, or wrong labels
retrieved, ranked low    → fusion or reranking
retrieved first, ignored → the prompt or the model
```

Three different fixes. Without provenance you are guessing between them.

### What it costs

**Two retrievals per query** instead of one. Measured at roughly 3–7 ms
for both on a 184-chunk corpus, so the cost is negligible here and grows
with corpus size.

**RRF scores are not similarities.** They are reciprocal-rank sums in the
region of 0.03 and carry no absolute meaning. This has a sharp practical
consequence: the abstention floor (`MIN_CONTEXT_SCORE = 0.25`) is applied
**only** to sigmoid-normalised rerank scores. Comparing it to an RRF value
would abstain on every single question. The two scales are kept explicitly
separate in `generate.py`, and a test pins that behaviour.

**BM25 is rebuilt in memory on every ingestion.** Fine for thousands of
chunks, untenable for millions — both the rebuild time and the resident
memory. `postgres_fts` exists so this is a choice rather than a ceiling.

## What was measured

On the shipped synthetic corpus, hybrid retrieval improved MRR by **+0.012**
over dense-only — and that difference is **not statistically significant**.
The reason is stated plainly in the README: the task is saturated, because
dense-only already places a relevant passage first on 94.8% of questions.
There is no headroom for any configuration to demonstrate an advantage.

The qualitative case survives the null result and is reproducible in one
click. For the query `"Circular 26 of 2019"`:

- dense-only ranks first a passage about **Circular 19 of 2016** — the
  wrong circular, exactly as predicted;
- only the lexical retriever finds the passage that actually cites
  Circular 26;
- the fused ranking puts the correct passage first.

An aggregate that cannot resolve a difference is not evidence that the
difference does not exist. Both readings are reported.
