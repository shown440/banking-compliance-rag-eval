> **Provenance.** This is the `production-fast-api-template` skill's
> own summary of `PYDANTIC_STANDARDS.md`, adopted as this project's standard. The skill
> shipped the summary only — the long-form companion document was not
> included with it — so this file is that summary verbatim, followed by
> how ClauseLens applies it.
>
> **উৎস:** skill-এর নিজের summary, হুবহু — নিচে ClauseLens কীভাবে মানে তা।
>
> 🟢 = convention, follow by default. 🟡 = unapproved decision, ask first.

---

## 6. Pydantic and structured-output rules (summary of PYDANTIC_STANDARDS.md) 🟢

**Models**

1. Use Pydantic v2 for API schemas, settings, LLM outputs and internal contracts that cross a trust boundary. Every non-settings model inherits `CustomModel` from `src/common/schemas/base.py`.
2. `CustomModel` accepts field names and aliases, sets `extra="forbid"` and provides `to_json_dict()` = `model_dump(mode="json")`. Provider payloads override with `extra="ignore"`, and settings use `extra="ignore"`.
3. Prefer declarative constraints (`Field(ge/le/min_length/max_length/pattern)`, `Literal`, `StrEnum`, `EmailStr`, `HttpUrl`) over custom validators. Use `model_validator(mode="after")` for cross-field rules. Validators do no I/O and raise `ValueError` with safe messages, never `assert`.
4. Every timestamp uses `UtcDatetime` (aware, normalized to UTC, serialized as ISO 8601 `Z`). **Naive datetimes are rejected**, never assumed to be UTC. Use `datetime.now(timezone.utc)`, never `utcnow()`.
5. Use discriminated unions (a `Literal` tag + `Field(discriminator=...)`) for multi-shape results. Build a `TypeAdapter` once per module for non-model types.
6. Separate `<Entity>Create` / `Update` / `Response` / internal models. ORM models aren't Pydantic. Apply PATCH with `exclude_unset=True`. Don't create a base class per domain.
7. Avoid double work. `response_model` re-validates returned data, `model_copy(update=)` and `model_construct()` skip validation, and model→dict→model hops are waste.
8. Serialize with `model_dump(mode="json")` / `model_dump_json()`. Use `jsonable_encoder` only for untyped mixed structures.

**Settings**

9. One `BaseSettings` class per domain or component, each with a unique env prefix, `SecretStr` secrets, required values without defaults, nested models via `env_nested_delimiter="__"` and an `@lru_cache` getter. There is no giant global class.
10. Never instantiate settings at import time. Validate the enabled components' settings in the lifespan at startup. In tests, override with `dependency_overrides`, `_env_file=None` and `cache_clear()`.

**Structured LLM outputs**

11. Output has three validation levels, and **all three are required**:
    - **(1) Generation constraints.** The provider's JSON schema, tool calls or JSON mode, where supported.
    - **(2) Pydantic validation.** `model_validate_json` against the full model.
    - **(3) Application validation.** Citations exist in the retrieved evidence, tools exist and are permitted, plans are consistent.
12. Output models are separate from API models, and every field has a `description`. Adapt the exported schema to the provider's capabilities. Don't assume every provider supports the same JSON Schema features, and keep enforcing stripped constraints in Pydantic.
13. Retries are bounded (3 by default 🟡), with separate budgets for validation and transport. Never retry forever. Never fill required fields with fabricated defaults. The final failure is a typed `StructuredOutputError`.
14. Correction feedback sent to the LLM contains only locations, messages and types (`errors(include_input=False, include_url=False, include_context=False)`), never secrets, prompts, raw inputs or internal IDs.
15. **RAG.** The LLM cites short evidence labels (`E1`…) that the application maps to real chunks. Every citation must exist in this request's evidence. Self-reported confidence is a coarse enum and **not a calibrated probability**. Pydantic can't prove the evidence supports the claim, so faithfulness is measured in `evaluation/`.
16. **Agents.** Validate plans, then tool arguments **before** execution, then tool results, then state updates (`validate_assignment=True`). **Pydantic validation isn't authorization.** Permissions, allowlists, sandboxing and confirmations are enforced in `execution/` and in the tools.
17. Validation is sync but fast, so do it inline. Profile before offloading, and move bulk validation to the background path.
18. Schema tests use synthetic data, a fake LLM client, no live calls and no credentials. Assert on error `type` and `loc`.

---

---

## How ClauseLens applies this

See [`docs/adr/0008-canonical-backend-structure.md`](../adr/0008-canonical-backend-structure.md)
for the adopted subset and every deviation, each with its reason.
