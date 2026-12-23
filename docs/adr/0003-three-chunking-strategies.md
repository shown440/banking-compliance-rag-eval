# ADR 0003 — Implement three chunking strategies and measure

**Status:** Accepted · **Date:** 2026-12-04

## Context

Chunk size and boundary placement are the most consequential and least
justified decisions in most RAG systems. The usual pattern is to pick 500
or 1000 characters, never revisit it, and be unable to say why.

On regulatory text the stakes are higher than usual. A fixed character
window splits mid-clause, which on legal text can sever a condition from
its exception — inverting the meaning of the passage that gets retrieved.

## Decision

**Implement three strategies and let the evaluation harness decide.**

| Strategy | Approach | Strength | Weakness |
|---|---|---|---|
| `fixed` | Sliding character window with overlap | Fast, predictable | Splits mid-clause |
| `recursive` | Paragraph → sentence → word | Natural boundaries | Structure-blind |
| `section` | Follows numbered provisions | A chunk is a complete, citable provision | Needs detectable structure |

`section` is the shipped default, because a provision is the unit a
compliance officer cites. An oversized provision is split, but **every
piece keeps the section label** — rendered `4.2 (2/3)` — so the citation
stays legally correct even when the text had to be divided.

When no structure is detectable, `section` falls back to `recursive`
rather than failing. Silent failure would be worse: the strategy would
appear to work while emitting one chunk per document.

## The heading heuristic, and why it exists

Detecting a numbered provision by pattern alone produced two false
positives on real text, both actively harmful. Both were found by
inspecting the chunk dump, and both are now regression-tested.

**1. An ordered list inside a provision.**

```
3.5 Enhanced due diligence ... shall comprise:
  1. approval of the relationship by senior management;
```

The list item matches `^\s*(\d+)[.)]\s+(text)`. Treating it as a new
provision severs the enumeration from the stem that gives it meaning —
precisely what section chunking exists to prevent.

**2. A cross-reference at the start of a line.**

```
...required under section 4.1 or
section 4.3 shall be liable to a fine of...
```

Here `4.3` begins a line but introduces nothing; it points elsewhere.
Splitting there filed a penalty clause under the wrong section label,
producing a **citation that is wrong in a way a reader trusts**.

The discriminator: a heading begins with a capital letter, prose continues
in lower case. Crude, inspectable, costs nothing, and the fallback when it
rejects everything is recursive chunking rather than failure. Markdown
`##` headings are exempt — an author declaring structure explicitly should
not be second-guessed.

## Consequences

### What this buys

A measured answer instead of an assertion, and the ablation reports it.

### What it costs

**Chunk ids are strategy-specific.** The id format is
`{doc_id}:{strategy_letter}{index}`, so `section` and `fixed` produce
disjoint id sets for the same document.

This is the single most common evaluation bug in RAG work. Golden labels
reference chunk ids; changing the strategy invalidates every one of them;
recall silently collapses toward zero; and the natural conclusion is that
the retriever regressed. It did not — the labels did.

Three mitigations, all implemented:

1. `validate_golden()` reports unresolvable references and **names the
   likely cause** rather than just the symptom. It runs in CI.
2. The strategy letter is embedded in the id itself, so a mismatch is
   diagnosable by eye.
3. The ablation scores any re-chunking configuration on **document ids**,
   projecting *both* the retrieved list and the relevant set, and flags
   the row as `document_level_scoring`.

That third point was itself a bug first. The initial implementation
expanded only the relevant set to every chunk of the document, which caps
`recall@k` at `k / |chunks in document|` — so a retriever that found the
right document every single time scored **0.195**. That is not a coarser
metric, it is a broken one. Projecting both sides fixed it, and a
regression test pins it.
