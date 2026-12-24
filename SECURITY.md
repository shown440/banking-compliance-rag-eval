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

All four were re-run against a checkout containing only what git tracks —
the same thing CI clones — and all four exit zero: pip-audit finds no
known vulnerabilities in a fresh `backend[dev]` environment, bandit
reports no issues at medium confidence and above, `npm audit
--audit-level=high` is clean, and `trivy fs` reports nothing at HIGH or
CRITICAL.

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

### 2. Two low-severity ESLint advisories

`@eslint/plugin-kit` below 0.3.4 has a regular-expression denial of
service in its config-comment parser, reachable only by linting a file
whose `/* eslint ... */` comment is crafted to be slow. Both advisories
are **low**, below the `--audit-level=high` threshold the job enforces,
and the affected code runs only in the linter on a developer's machine or
a CI runner — never in the application. They clear with an ESLint major,
which is scheduled with the next lint-rule review rather than taken as a
drive-by bump.

Reproduce: `cd frontend && npm audit`.

### 3. Previously listed here, now fixed

Kept visible because a disappearing exception looks like a silenced one.

| Was accepted | Why it is no longer an exception |
|---|---|
| The dev toolchain needed four major upgrades (vite, vitest, `@vitest/coverage-v8`, jsdom) | Taken: **vite 8.4.6, vitest 4.1.12, coverage-v8 4.1.12, jsdom 29.1.1**, with `engines.node` moved to `^20.19.0 || >=22.12.0` to match vite 8's range — the CI test jobs stay on Node 20, which resolves to 20.19.x and satisfies it, while the web image's builder stage moved to `node:22-alpine` — and the Rolldown bundler's `output.codeSplitting.groups` replacing the `manualChunks` object it no longer accepts. All 88 unit tests, the linter, the production build, the bundle-split check and the Docker image build pass on the new toolchain. |
| `@playwright/test` 1.49.1 carried a HIGH advisory | Upgraded to **1.66.1**, the first fixed release. The end-to-end tool runs in CI against a real browser, so it is part of the supply chain like anything else. All 14 specs pass on it: 13 passed, 1 skipped. |
| React Router's open redirect was argued unreachable | Upgraded instead: **react-router-dom 7.18.8**. The argument was sound but it had to be re-made on every review, and a second advisory then arrived in the same package — `CVE-2026-139998`, a denial of service through regular-expression route matching, rated HIGH and fixed only in 7.18.3 or 8.3.1. Only eight files import the router and all use core APIs unchanged in v7, so the upgrade was smaller than the exception it replaced. |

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
  Appends are serialised by a transaction advisory lock and `previous_hash`
  is `UNIQUE`, so two simultaneous writers cannot fork the chain — a defect
  that was found in a live trail and is now covered by two regression
  tests.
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
