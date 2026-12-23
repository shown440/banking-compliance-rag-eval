# Golden dataset

`questions.jsonl` — 40 hand-labelled evaluation questions, one JSON object
per line. 32 answerable, 8 deliberately unanswerable.

> **This file is the most valuable artefact in the repository, and the least
> glamorous.** Every metric reported anywhere depends on these labels being
> right. Labelling took longer than building the retriever — which is the
> honest ratio, and the reason the numbers in the README mean anything.
>
> এই ফাইলটাই পুরো প্রজেক্টের সবচেয়ে মূল্যবান অংশ। রিট্রিভার বানানোর চেয়ে
> এই label লেখায় বেশি সময় লেগেছে — আর সেজন্যই README-র সংখ্যাগুলোর মানে আছে।

## Composition

| Dimension | Breakdown |
|-----------|-----------|
| Answerable | 32 (80%) |
| Abstention tests | 8 (20%) |
| Categories | threshold 4 · deadline 5 · definition 5 · procedure 5 · ratio 9 · retention 2 · penalty 2 · out_of_scope 8 |
| Difficulty | easy 12 · medium 23 · hard 5 |
| Multi-chunk answers | 3 |
| Multi-document answers | 2 |

## Field reference

| Field | Meaning |
|-------|---------|
| `qid` | Stable primary key. Never reuse one for a different question. |
| `question` | Asked verbatim. No preprocessing. |
| `relevant_chunk_ids` | Ground truth for retrieval metrics. **Strategy-specific** — see the warning below. |
| `relevant_doc_ids` | Document-level fallback, used when chunk ids cannot resolve. |
| `expected_answer_points` | Exact strings a correct answer must contain. Coverage scoring is a deterministic substring check. |
| `is_answerable` | `false` marks an abstention test. |
| `category` | Groups questions so per-category weakness is visible. |
| `difficulty` | Author's judgement. Informational only; not used in scoring. |
| `notes` | Why this question is here, and what it is testing. |

## ⚠ Chunk ids are strategy-specific

A `chunk_id` looks like `1dfd4f8bf404:s0019`:

```
1dfd4f8bf404   document id — derived from the FILENAME, so it survives
               re-ingestion and content edits
s              chunking strategy — s=section, f=fixed, r=recursive
0019           ordinal within the document under that strategy
```

**Changing the chunking strategy changes every chunk id.** Labels written
for `section` do not resolve under `fixed`, recall silently collapses
toward zero, and it looks exactly like a retriever regression.

This is the single most common evaluation bug in RAG work. The harness
detects it rather than letting you chase it:

```bash
clauselens golden validate     # reports unresolvable references explicitly
```

The ablation study handles it by falling back to **document-level**
scoring for any configuration that re-chunks the corpus, and flags each
such row as `document_level_scoring: true` — coarser, comparable, and
declared instead of hidden.

## Labelling rules

| Rule | Why |
|------|-----|
| 20–50 questions | Fewer and one mislabel moves a metric by several points; more and hand-verification stops happening, which is worse. |
| 15–20% unanswerable | Without these the abstention rate is unmeasured, and a system that always answers scores the same as one that knows when to stop. |
| `expected_answer_points` are **exact** figures or defined terms | Coverage scoring is a substring check: deterministic, free, reproducible — and paraphrase-blind, which is why the points must be the literal strings. |
| Include multi-chunk questions | Real answers span provisions. A set of single-chunk questions over-reports recall. |
| Include a *hard* abstention test | `Q035` asks about a circular the corpus references but does not contain. Retrieval surfaces apparently-relevant context, so the system must decline anyway. Easy abstention tests (questions with no related text at all) are passed by accident. |
| Verify every label by hand | Wrong ground truth produces confidently wrong metrics, and looks identical to a broken retriever. |

## Regenerating after a corpus change

```bash
clauselens ingest --reset                 # 1. re-index
clauselens chunks --limit 200             # 2. inspect the new chunk ids
clauselens golden validate                # 3. see exactly what broke
clauselens golden label                   # 4. re-point the labels
```

`clauselens golden label --suggest` can draft candidate questions from a
passage using the LLM. Those are **drafts for a human to verify, never
labels**. Auto-generated ground truth measures the generator's agreement
with itself — circular reasoning with extra steps.
