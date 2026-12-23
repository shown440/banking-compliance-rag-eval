# ADR 0007 — Ship a synthetic corpus, not real regulatory documents

**Status:** Accepted · **Date:** 2026-12-04

## Context

The system retrieves from a corpus of regulatory documents. For a public
repository, that corpus has to come from somewhere, and there are four
options: real published regulation committed to the repository, real
regulation fetched at runtime, an employer's internal documents, or
fabricated text.

The third is disqualifying and is not considered further. Using an
employer's internal material in a personal portfolio project is a
confidentiality breach regardless of how the repository is licensed.

## Decision

**Ship a synthetic corpus of five fabricated documents**, each watermarked
in its own first lines and in the repository's documentation, plus tooling
for substituting real documents.

```
data/corpus/
  synthetic-aml-cft-guidelines.md            AML/CFT: thresholds, STR, PEP, EDD
  synthetic-capital-adequacy-framework.md    Basel-style: CET1, CAR, LCR, NSFR
  synthetic-kyc-cdd-circular.md              KYC: identification, beneficial ownership
  synthetic-operational-risk-guidelines.md   BCP, outsourcing, incident notification
  synthetic-consumer-protection-circular.md  Complaints, disclosure, redress
```

Every threshold, deadline, penalty and section number is invented. The
documents imitate the **structure** of published regulation — numbered
provisions, defined terms, circular references, cross-references — because
that structure is what the retrieval design responds to.

## Alternatives considered

**Commit real published regulation.** Rejected. Reading a public PDF and
redistributing it in a repository are different acts, and each publisher's
terms differ. The licensing question would need answering per document, for
no benefit to the demonstration.

**Fetch real documents at runtime.** Rejected. Scraping a regulator's site
from a portfolio project is inconsiderate at best, a URL hardcoded today is
a dead link in six months, and the published metrics would stop being
reproducible the moment a circular was revised.

**An empty corpus with instructions.** Rejected. The repository would
clone into a state where nothing runs and the README's metric tables are
blank — which is precisely the "it seems to work" posture this project
exists to argue against.

## Consequences

### What this buys

**Reproducible published numbers.** Anyone cloning the repository can
reproduce every figure in the README exactly, because the corpus ships
with it. That is the property that makes the metrics checkable rather than
claimed.

**Stable golden labels.** A real circular gets revised, chunk ids shift,
and hand-written labels break. A fabricated corpus does not move.

**No licensing or confidentiality question at all.**

**Deliberately hard cases.** Because the corpus is authored, it contains
the specific difficulties the design responds to:

- `Circular 26 of 2019` and `Circular 24 of 2018`, one superseding the
  other in part — near-identical embeddings, opposite legal effect;
- `within 30 days` appearing in four unrelated provisions across three
  documents, so a question must be answered from the right one;
- `24 hours` in four places: terrorist-financing reports, a capital-ratio
  breach, a sanctions match, and an operational incident;
- `BDT 50,000` and `BDT 50,00,000` in the same document, one order of
  magnitude apart.

Two of the five documents exist purely as distractors, added after the
first evaluation showed the three-document corpus was too easy.

### What it costs

**The headline numbers describe synthetic text.** Recall@5 of 0.988 says
the retriever handles *this* corpus, not that it would handle the Basel
framework. The README states this directly, and it is the most important
caveat in the repository.

**Synthetic regulation is tidier than the real thing.** Consistent
formatting, no scanned pages, no OCR noise, no tables split across page
breaks, clean section numbering. Real documents are messier, and retrieval
on them is harder in ways this corpus does not exercise.

**It contributed to the saturation problem** in
[ADR 0006](0006-statistical-significance-in-the-harness.md). Authored
questions against authored documents are easier than real queries against
real text, which is part of why the ablation cannot resolve configuration
differences.

## The safeguards

Fabricated text being mistaken for real regulation is the one failure this
project must not permit, so it is prevented structurally rather than by
anyone remembering:

| Layer | Safeguard |
|---|---|
| The documents | A `FABRICATED DOCUMENT` banner in the first lines of each |
| Loading | `is_synthetic()` detects the marker and stores it on the row |
| Database | `documents.is_synthetic`, queryable |
| API | `/corpus/stats` reports `all_documents_synthetic` |
| UI | A banner on every screen that can display an answer |
| Prompt | The system prompt tells the model the passages are synthetic and not to present them as law |
| `/health` | `synthetic_corpus: true` |

## Using real documents

The substitution path is supported, not theoretical:

```bash
clauselens fetch-corpus          # prints sources and the rules; downloads nothing
cp your-document.pdf data/corpus/
clauselens ingest --reset
clauselens golden validate       # labels will need re-pointing — this says which
clauselens chunks --limit 200    # find the new ids
clauselens golden suggest <chunk_id>   # draft questions for a HUMAN to verify
```

`fetch-corpus` deliberately downloads nothing. It names the publishers —
BFIU, Bangladesh Bank, BIS, FATF, EBA, ECB — and states the rules: use only
published documents, check each publisher's terms before redistributing,
prefer linking to committing, and state the corpus provenance in the README.
