> **Provenance.** This is the `production-fast-api-template` skill's
> own summary of `API_SECURITY.md`, adopted as this project's standard. The skill
> shipped the summary only — the long-form companion document was not
> included with it — so this file is that summary verbatim, followed by
> how ClauseLens applies it.
>
> **উৎস:** skill-এর নিজের summary, হুবহু — নিচে ClauseLens কীভাবে মানে তা।
>
> 🟢 = convention, follow by default. 🟡 = unapproved decision, ask first.

---

## 10. API and agent security rules (summary of API_SECURITY.md and AGENT_SECURITY.md) 🟢

**Authentication and tokens**

1. **Default deny.** Every route declares authentication and authorization dependencies; public routes are an explicit allowlist checked by a test.
2. Use the approved IdP via OIDC/OAuth 2.0 (Authorization Code + PKCE; client credentials for services). No custom auth protocol, no authorization server in this service, no implicit or password grant.
3. JWTs are validated in `auth/tokens.py`: **algorithms pinned per issuer**, signature, `iss`, `aud`, `exp`/`nbf` (small leeway 🟡), `typ`, scopes. Never trust `alg`, `jku`, `x5u` or `jwk` from the header. JWKS is cached, refreshed off the event loop and fails closed.
4. Browsers use a BFF with HttpOnly cookies and CSRF protection; no tokens in `localStorage`. No secrets or sensitive data in JWT payloads.

**Access control**

5. Authorize function, object, tenant, department and field access server-side. **Every client-supplied ID** is checked (path, body, nested, batch, tool arguments). UUIDs aren't authorization. Server-controlled fields never appear in input models.
6. Services and agents use their own identities; on-behalf-of calls carry the user's **narrowed** scope. Jobs carry principal IDs and workers re-check.

**Input, output and processing**

7. Limits on body size, JSON depth, pagination, prompt length and uploads. Uploads are checked by signature, size and name; filenames are never paths. Parameterized SQL, no shell, `defusedxml`, `yaml.safe_load`, no pickle.
8. All user- or model-influenced outbound URLs go through the SSRF destination policy (allowlist, DNS pinning, block private and metadata IPs, re-validate redirects), backed by network egress controls.
9. Explicit `response_model`s, `ErrorResponse` without internals, correct status codes (403 `insufficient_scope`), security headers from `common/security/headers.py`, HSTS at the TLS edge, no `Server` header, explicit CORS origins.
10. Rate limits, quotas and LLM/agent token and cost budgets are **distributed across ECS tasks**, keyed per user, tenant, key, endpoint and IP (backend 🟡).

**RAG and agents**

11. RAG applies the caller's `AccessScope` as a store filter **before ranking**, re-checks ACLs after retrieval, keeps provenance on every chunk and propagates deletions and ACL changes. Retrieved content is untrusted.
12. Agents: effective permissions = user ∩ agent profile ∩ tenant policy. Planning, authorization and execution are separate; **a plan never grants permissions**; authorization is re-checked right before each sensitive action; approvals bind to the argument hash; tool and MCP outputs are untrusted (AGENT_SECURITY §4).

**Infrastructure, monitoring and delivery**

13. ECS: execution role only pulls images, reads referenced secrets and writes logs; the task role is least-privilege per service. Secrets from Secrets Manager/SSM as `SecretStr`. Private subnets, non-root, read-only root filesystem, controlled ECS Exec, encrypted SQS with DLQs and no sensitive payloads.
14. Security events are typed `AuditEvent`s with request and correlation IDs. **Never log** tokens, passwords, keys, raw confidential documents or unnecessary PII.
15. `tests/security/` covers auth bypass, JWT, BOLA, BFLA, cross-tenant, rate limits, uploads, SSRF, injection, disclosure, prompt injection, agent escalation and unauthorized RAG with synthetic fixtures. No testing of external systems without authorization.
16. CI (when created): secret, dependency, SAST, image and IaC scanning, SBOM, pinned dependencies, protected branches and reviews, deploy approvals, rollback, severity-based gates with a documented exception process.

**Open decisions 🟡:** IdP and token format, algorithms and lifetimes, BFF details, local accounts, policy engine, 404 vs 403, on-behalf-of mechanism, limits, malware scanning, egress allowlists, rate-limit backend, vector-store tenancy, approval tool list, sandboxing, audit sink, CI tools and SLAs (full lists in API_SECURITY.md §17 and AGENT_SECURITY.md §11).

---

---

## How ClauseLens applies this

See [`docs/adr/0008-canonical-backend-structure.md`](../adr/0008-canonical-backend-structure.md)
for the adopted subset and every deviation, each with its reason.
