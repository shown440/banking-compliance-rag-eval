# ADR 0001 — Postgres + pgvector as the single system of record

**Status:** Accepted · **Date:** 2026-12-04

## Context

The system must store documents, their chunks, dense embeddings, the
hand-labelled golden dataset, every evaluation run, user accounts and an
append-only audit trail. It is a multi-user application with
authentication and role-based authorisation, and the domain is financial
compliance.

The original project sketch specified ChromaDB — a file-based vector store
that requires no server.

## Decision

**PostgreSQL 16 with the pgvector extension is the single system of
record.** Everything lives in one database, in four schemas:

```
rag_core    documents · chunks (dense vector + generated tsvector) · ingest_runs
rag_eval    golden_questions · eval_runs · eval_question_results
            ablation_studies · ablation_entries
rag_auth    users · refresh_tokens · login_attempts
rag_audit   audit_events  (append-only, hash-chained)
```

The `VectorStore` Protocol is retained with **three** implementations:

| Implementation | Role |
|----------------|------|
| `pgvector` | Default and production path |
| `memory` | The ablation harness and the test suite |
| `chroma` | Fully wired and tested, so the swap is demonstrable |

## Alternatives considered

**ChromaDB as the vector store, Postgres for everything else.** Rejected:
two systems of record. The index would live on one container's local
disk, so API replicas could not share it; there would be no transaction
spanning the document metadata and its vectors; and the index would sit
outside the database backup.

**A dedicated vector database (Qdrant, Weaviate, Milvus).** Rejected for
this scale. They are better at tens of millions of vectors. At the
thousands-to-low-millions this project targets, pgvector's HNSW index is
competitive, and adding a second stateful service to operate is a real
cost with no corresponding benefit here.

**Postgres full-text search only, no vectors.** Rejected: it cannot match
a paraphrase. See [ADR 0002](0002-hybrid-retrieval-with-rrf.md).

## Consequences

### What this buys

**One transaction boundary.** An ingestion writes documents, chunks,
vectors, the ingest record and an audit row, and either all of it commits
or none does. A half-written index is worse than no index, because its
metrics look plausible.

**Hybrid retrieval in one query against one table.** The `chunks` row
holds the passage, its `vector(384)` embedding and a generated `tsvector`.
A chunk therefore cannot be present in the lexical index and absent from
the vector index — they are columns of the same row, written by the same
INSERT. With two separate stores that inconsistency is possible,
undetectable from outside, and shows up only as unexplained recall loss.

**One backup, one place to audit.** A compliance tool is asked "where is
the data and who touched it". One answer.

**A shared index across replicas.** Scaling the API horizontally needs no
index replication.

### What it costs

**An operational dependency.** `git clone && make dev` needs Docker.
Mitigated: `VECTOR_STORE=memory` and `VECTOR_STORE=chroma` both run with
no database at all, so someone reading the code can exercise the full
pipeline immediately.

**The embedding dimension is fixed at migration time.** `vector(384)` is
a typed column. Changing the embedding model changes the dimension and
invalidates every stored vector, so it requires a migration rather than
a configuration edit. That is arguably correct — the existing vectors
genuinely are unusable — and `make reindex` performs it.

**HNSW is approximate.** A nearest-neighbour query can miss a true
neighbour. This matters for the ablation specifically: a measured
difference between two configurations must not be an artefact of the
index. That is why the ablation uses the in-memory store, which does
exact search.

## Verification

The guarantee this ADR rests on is enforced in code, not left to care:
`PgVectorStore` reads the embedding model recorded on existing rows and
**refuses every query** when it disagrees with the configured model.

That check exists because this is the one failure in a RAG system that
produces no error at all. Cosine distance between vectors from two
different models returns a perfectly ordinary number, so the system keeps
answering, confidently, from noise. `DimensionMismatchError` turns a
silent correctness failure into a loud startup failure.
