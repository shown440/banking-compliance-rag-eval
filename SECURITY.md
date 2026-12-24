# Security

This is a portfolio project with a synthetic corpus. It is not a product,
it holds no real customer data, and it has never been deployed. What
follows is still written as a real policy, because a compliance tool that
cannot describe its own security posture is making a claim it has not
checked.

## Reporting a vulnerability

Open a [GitHub issue](https://github.com/shown440/banking-compliance-rag-eval/issues)
describing what you found and how to reproduce it. There is no private
disclosure channel and no bug bounty: nothing here is in production, so
there is nothing to disclose privately *about*.

## What is scanned, and when

Every push and pull request runs a `security` job. All four scanners
block the build.

| Scanner | What it looks at | Threshold |
|---|---|---|
| `pip-audit` | The Python packages actually installed by CI — the base dependencies plus `dev` | Any known advisory |
| `bandit` | `backend/src`, static analysis for insecure Python patterns | Medium confidence, medium severity and above |
| `npm audit` | The frontend dependency tree | High and critical |
| `trivy fs` | The whole working tree: dependency manifests, Dockerfiles, compose files and committed secrets | HIGH and CRITICAL, fixed issues only |

Run the same checks locally:

```bash
make audit-deps     # dependency and static scans
make audit-python   # pip-audit + bandit
make audit-node     # npm audit
```

## Known findings that are not fixed, and why

An empty list here would mean the scanners were tuned until they were
quiet. These are the current exceptions, each with the reason it is an
exception rather than a fix.

### 1. The `chroma` extra carries unpatched advisories

`chromadb` and its `orjson` dependency have open advisories with **no fix
version published**. The extra exists to demonstrate that the vector
store is swappable ([ADR 0002](docs/adr/0002-hybrid-retrieval-with-rrf.md), and the store abstraction it describes);
it is not installed by default, not installed in CI, and not installed in
the Docker image. The default store is Postgres with pgvector.

Reproduce: `pip install -e "backend[chroma]" && pip-audit`.

### 2. The dev toolchain needs major upgrades to clear four advisories

`vite`, `vitest`, `@vitest/coverage-v8` and `jsdom` have advisories whose
only fix is a major version bump (vite 5 → 8, vitest 2 → 4, jsdom 25 →
29). All four are **build and test tooling**: none of them ships in the
bundle the browser receives, and the vite advisory is specific to the
development server's request handling, which is never exposed outside a
developer's machine.

They are left pinned because a toolchain major is a change with its own
test matrix, not a dependency bump, and doing it carelessly is the more
likely way to break something. `npm audit --audit-level=high` therefore
runs with these paths acknowledged rather than silenced — the job prints
them on every run.

### 3. React Router's open-redirect advisory is not reachable here

`react-router` 6.30.6 carries a high advisory for an open redirect via a
backslash in `<Link>` and `useNavigate`, fixed only in v7. **Every
navigation target in this application is a literal from one constants
table**, never a value from a URL, a form or an API response:

```bash
grep -rn "navigate(\|<Link\|to={" frontend/src --include=*.jsx --include=*.js
```

Every hit resolves to `PATHS.*` or to a helper that builds a path from an
internal id. A user cannot supply a destination, so there is no redirect
to open. The second advisory in the same package concerns SSR hydration;
this is a static SPA with no server-side rendering.

If a feature ever takes a destination from a request — a `?next=` return
URL after login, for example — this exception stops being valid and the
major upgrade becomes the fix.

## Security properties this project does claim

Each of these is enforced in code and covered by tests, not asserted in
documentation:

- **Passwords** are Argon2id with per-user salts; failed attempts lock the
  account for a configured window.
- **Access tokens** live in memory only, 15-minute lifetime. The refresh
  token is an httpOnly, SameSite=Lax cookie scoped to the refresh path.
- **Authorisation** is enforced by FastAPI dependencies on every route,
  with four ordered roles. Audit endpoints are admin-only.
- **The audit trail** is append-only and hash-chained; the verifier checks
  both each row's content and its linkage, so a deleted row is detected.
- **Uploads** pass seven checks before anything is written, including
  filename reduction — the filename becomes both a path and a document id.
- **Rate limits** are enforced in Redis so they survive a second replica,
  with a stricter limit on the login route.
- **Production boot** is refused on demo credentials, a default secret, a
  permissive CORS list, an open metrics endpoint or a missing database
  URL.
- **Secrets** are never committed: `.env` is ignored, `.env.example` holds
  placeholders only, and CI greps the tree for a tracked `.env`.

## What this project does not do

Stated because an unstated gap reads as an oversight: no secret manager,
no SSO, no multi-tenancy, no PII redaction, no WAF, no DDoS protection, no
penetration test. All are listed with effort estimates in
[§9.5 of the engineering guide](ENGINEERING-GUIDE.md#95-the-gaps-numbered).
