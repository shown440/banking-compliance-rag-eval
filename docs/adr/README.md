# Architecture decision records

Each file records one decision: what was chosen, what was rejected, and
what it costs. The consequences section is the part worth reading — a
decision with no stated downside has not been thought through.

প্রতিটা ফাইলে একটা সিদ্ধান্ত: কী বেছে নেওয়া হলো, কী বাদ দেওয়া হলো, আর
তার দাম কী। "Consequences" অংশটাই আসল — যে সিদ্ধান্তের কোনো অসুবিধা লেখা
নেই, সেটা ভালোভাবে ভাবাই হয়নি।

| ADR | Decision | Status |
|-----|----------|--------|
| [0001](0001-postgres-pgvector-as-system-of-record.md) | Postgres + pgvector as the single system of record, not a file-based vector store | Accepted |
| [0002](0002-hybrid-retrieval-with-rrf.md) | Hybrid retrieval fused by Reciprocal Rank Fusion, not weighted score averaging | Accepted |
| [0003](0003-three-chunking-strategies.md) | Implement three chunking strategies and measure, rather than pick one | Accepted |
| [0004](0004-synchronous-sqlalchemy.md) | Synchronous SQLAlchemy, not async | Accepted |
| [0005](0005-separate-judge-model.md) | Configure the evaluation judge separately from the generator | Accepted |
| [0006](0006-statistical-significance-in-the-harness.md) | Report confidence intervals, p-values and minimum detectable effect | Accepted |
| [0007](0007-synthetic-corpus.md) | Ship a synthetic corpus rather than real regulatory documents | Accepted |
| [0008](0008-canonical-backend-structure.md) | Adopting the canonical FastAPI + RAG backend structure | Accepted |
