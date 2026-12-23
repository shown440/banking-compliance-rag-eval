> **Provenance.** This is the `production-fast-api-template` skill's
> own summary of `GUARDRAILS.md`, adopted as this project's standard. The skill
> shipped the summary only — the long-form companion document was not
> included with it — so this file is that summary verbatim, followed by
> how ClauseLens applies it.
>
> **উৎস:** skill-এর নিজের summary, হুবহু — নিচে ClauseLens কীভাবে মানে তা।
>
> 🟢 = convention, follow by default. 🟡 = unapproved decision, ask first.

---

## 8. Guardrail rules (summary of GUARDRAILS.md) 🟢

1. Guardrails check **content risk** (harmful content, PII, prompt injection, denied topics). They don't replace Pydantic validation, citation checks, authorization or evaluation, and a system prompt is not a guardrail.
2. Checkpoints: **G0** documents at ingestion, **G1** request input, **G2** untrusted retrieved context, **G3** answer output (after L2/L3 validation, on user-visible text), **G4** tool input (after authorization), **G5** tool output, **G6** final agent response. Background jobs are guarded too.
3. All checks go through the shared `src/guardrails/` service, and vendor clients live in `providers/guardrails/`. Every check returns a typed `GuardrailVerdict`: `passed`, `denied`, `suppressed`, `redacted` 🟡 or `not_evaluated`.
4. An input denial stops the pipeline before retrieval, the LLM or the tool runs. An output suppression withholds the entire reply. Clients get a stable code and a generic message. Categories and scores stay in logs.
5. **Fail closed.** `not_evaluated` refuses the request (`503` + `Retry-After` on the API). Fail-open needs approval per surface.
6. Denials are **never retried** or regenerated around. Only transport failures of the guardrail call get a bounded retry. Never feed finding details to the model.
7. Layer the enforcement points: in-app checks (required for our API and in-process RAG/agents), gateway policy for AgentCore Gateway targets 🟡, and ingestion-time checks. Each tool in the registry declares its enforcement point.
8. Gateway (Bedrock Guardrails in AgentCore Policy) 🟡: Cedar `forbid … when guardrails` for input, `suppressOutput` for output. Data paths (`context.input.*`, `context.output.*`) must exist in the target schema, so generate schemas from Pydantic models. Interpret results by body: an MCP denial is HTTP 200 with JSON-RPC `-32002`. Roll out in log-only mode, check Region availability, and alarm on "could not be evaluated".
9. Guardrails AI 🟡: pinned PyPI validator packages only (no hub URIs, hub tokens or remote inference), used behind a checker. No `Guard.for_pydantic` or guard-driven LLM calls, no embedded Flask server, and no content-rewriting on-fail actions without approval.
10. Thresholds, categories, mode and `policy_version` are settings or policy, not literals. Pin a published managed-guardrail version. New policies start in log-only mode.
11. Sync guardrail SDKs and ML validators are offloaded with a dedicated limiter and client timeouts. Deterministic validators run inline and first.
12. Never log triggering text. Alarm on `not_evaluated` spikes and block-rate shifts. Measure false positives and negatives with paired harmful and benign datasets in `evaluation/datasets/guardrails/`, including indirect injection.

---

---

## How ClauseLens applies this

See [`docs/adr/0008-canonical-backend-structure.md`](../adr/0008-canonical-backend-structure.md)
for the adopted subset and every deviation, each with its reason.
