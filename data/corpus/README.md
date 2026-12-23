# Sample corpus — SYNTHETIC

> **Every document in this directory is fabricated.**
> এখানের কোনো ডকুমেন্টই আসল নিয়ম বা সার্কুলার নয় — সব বানানো।

These files were written for this repository to demonstrate and measure a
retrieval system. They deliberately imitate the **structure** of published
financial regulation — numbered provisions, defined terms, circular
references, monetary thresholds, cross-references — because that structure
is what the retrieval design responds to.

They do **not** reproduce, paraphrase or approximate the content of any
real circular, guideline or standard. Every threshold, deadline, penalty
and section number is invented.

## Why synthetic rather than real documents

| Reason | Detail |
|--------|--------|
| No licensing ambiguity | Nothing here is anyone else's copyright. |
| No proprietary material | No employer's internal document is involved, directly or indirectly. |
| Reproducible metrics | The published evaluation numbers can be reproduced by anyone cloning the repository, because the corpus ships with it. |
| Stable golden labels | A real circular gets revised; `chunk_id`s shift and hand-written labels break. |

## Using real documents instead

The corpus is a directory of files — swap it and everything downstream
works unchanged:

```bash
# 1. Fetch published regulatory documents (prints sources, downloads nothing
#    you have not approved)
clauselens fetch-corpus --list

# 2. Drop PDFs into this directory, then re-index
clauselens ingest --reset

# 3. Re-label the golden set against the new chunk ids
clauselens label-golden
```

**Only ever use publicly published documents** — regulator websites, BIS,
FATF, EBA. Never an internal or customer document. The guide's data-scope
section covers this.

## What is here

| File | Imitates | Used by golden categories |
|------|----------|---------------------------|
| `synthetic-aml-cft-guidelines.md` | An AML/CFT guideline with reporting duties | `threshold`, `deadline`, `definition`, `penalty`, `retention` |
| `synthetic-capital-adequacy-framework.md` | A Basel-style capital framework | `threshold`, `ratio`, `definition` |
| `synthetic-kyc-cdd-circular.md` | A customer due-diligence circular | `procedure`, `definition`, `risk_rating` |

Together they contain the three features that make regulatory retrieval
hard, each of which the evaluation harness measures:

1. **Exact references** — `Circular 26 of 2019` versus `Circular 24 of 2018`.
   Near-identical embeddings, unrelated legal meaning. This is the case for
   hybrid retrieval, and the Retrieval Lab shows it happening.
2. **Precise figures** — thresholds that must be quoted exactly, never
   rounded or paraphrased.
3. **Cross-references** — a provision whose meaning depends on another,
   which is why `section` chunking keeps provisions whole.
