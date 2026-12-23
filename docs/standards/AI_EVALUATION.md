> **Provenance.** This is the `production-fast-api-template` skill's
> own summary of `AI_EVALUATION.md`, adopted as this project's standard. The skill
> shipped the summary only — the long-form companion document was not
> included with it — so this file is that summary verbatim, followed by
> how ClauseLens applies it.
>
> **উৎস:** skill-এর নিজের summary, হুবহু — নিচে ClauseLens কীভাবে মানে তা।
>
> 🟢 = convention, follow by default. 🟡 = unapproved decision, ask first.

---

## 9. AI evaluation rules (summary of AI_EVALUATION.md) 🟢

1. Evaluation is **offline**: never in the interactive request path, never blocking the event loop. Large runs use the worker path.
2. `src/evaluation/` = contracts, registry and adapters only, with **lazy** DeepEval/Ragas imports in an optional dependency group 🟡. Importing `src.main` never imports `deepeval` or `ragas`. Everything else lives in `evaluation/`.
3. Every result is an `EvaluationResult` whose value is **numeric, binary, categorical or unavailable**. Missing fields, judge errors and timeouts are `unavailable` with a reason, never `0`.
4. **Deterministic checks never use an LLM judge:** JSON validity, schema compliance, enums, citation IDs, document references, retrieval IDs (P@K, R@K, Hit@K, MRR, NDCG@K), tool names and tool-argument schemas.
5. Starter suites: RAG = faithfulness, answer relevancy, contextual precision, contextual recall; agents = task completion, tool correctness, plus a deterministic end-state check. Add more as workflows grow.
6. **Ragas:** use the `ragas.metrics.collections` API with `llm_factory` and `await metric.ascore(...)`. The legacy `ragas.metrics.*` classes, `evaluate()` and `RunConfig` are deprecated. **DeepEval:** use native metrics with an explicit judge `model=`; DeepEval's Ragas wrapper is not a second implementation.
7. Scores from different frameworks aren't comparable, even for metrics with the same name. Registry keys are framework-prefixed.
8. Evaluate every retrieval stage on its own output, with stage and K in the metric name; filter violations are a security invariant (0 allowed).
9. Citations: structural validity and reference validity are deterministic; evidence support is judged. A citation present is not proof of correctness.
10. Reference-based metrics need human-authored or human-reviewed references. LLM-generated references are candidates, not ground truth. Held-out sets never leak into prompts, fixtures or tuning.
11. The runner owns bounded concurrency, timeouts, retries, token and cost accounting, cancellation and partial failures for both frameworks.
12. CI tiers: **Tier 1** deterministic (every change, no LLM), **Tier 2** small budgeted LLM suite, **Tier 3** comprehensive offline. No GitHub workflows until asked.
13. Thresholds are per metric × dataset × use case in `evaluation/config/thresholds.yaml`, `null` until baselined and approved. Never average unrelated metrics; keep raw per-sample results.
14. Judges are calibrated against human-labeled sets and re-calibrated on any model, framework, template or rubric change. Everything is versioned.
15. Synthetic data only; nothing goes to external judges or evaluation platforms (Confident AI, DeepEval `system_one` mode) without authorization.

**Open decisions 🟡:** framework choice per project, pinned versions, judge provider/model/hosting, thresholds and gating, claim segmentation, dataset storage and access, tracing hook design, budgets, calibration sample sizes (full list in AI_EVALUATION.md §18).

---

---

## How ClauseLens applies this

See [`docs/adr/0008-canonical-backend-structure.md`](../adr/0008-canonical-backend-structure.md)
for the adopted subset and every deviation, each with its reason.
