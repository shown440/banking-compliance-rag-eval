# ═══════════════════════════════════════════════════════════════════
#  ClauseLens — one entry point for every operation.
#
#  `make help` lists everything. The targets wrap the `clauselens` CLI
#  rather than reimplementing anything, so there is exactly one code path
#  per operation whether it is reached from a terminal, from CI, or over
#  HTTP.
#
#  প্রতিটা target আসলে `clauselens` CLI-কেই ডাকে — কোনো যুক্তি দুবার লেখা
#  হয়নি। তাই Makefile, CI আর API — তিনটেই একই কোডপথ ব্যবহার করে।
# ═══════════════════════════════════════════════════════════════════

.DEFAULT_GOAL := help
SHELL := /bin/bash

VENV        := .venv
PY          := $(VENV)/bin/python
PIP         := $(VENV)/bin/pip
CLI         := $(VENV)/bin/clauselens
RUFF        := $(VENV)/bin/ruff
PYTEST      := $(VENV)/bin/python -m pytest
ALEMBIC     := $(VENV)/bin/alembic
COMPOSE     := docker compose

# Python 3.12, not newer: torch publishes no wheels for the newest
# interpreters, and building it from source is an hour wasted.
PYTHON_BIN  ?= python3.12

.PHONY: help
help: ## Show this help
	@echo ""
	@echo "  ClauseLens — Banking Compliance RAG"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-22s\033[0m %s\n", $$1, $$2}'
	@echo ""

# ── Setup ─────────────────────────────────────────────────────────

.PHONY: install
install: ## Create the venv and install everything (backend + frontend)
	$(PYTHON_BIN) -m venv $(VENV)
	$(PIP) install --upgrade pip setuptools wheel
	cd backend && ../$(PIP) install -e ".[local,dev]"
	cd frontend && npm install
	@echo ""
	@echo "Next:  make env && make secret"

.PHONY: install-ci
install-ci: ## Install without the heavy ML extras (what CI uses)
	$(PYTHON_BIN) -m venv $(VENV)
	$(PIP) install --upgrade pip
	cd backend && ../$(PIP) install -e ".[dev]"

.PHONY: env
env: ## Copy every .env.example to .env (never overwrites)
	@for pair in ".env.example:.env" "backend/.env.example:backend/.env" "frontend/.env.example:frontend/.env"; do \
		src=$${pair%%:*}; dst=$${pair##*:}; \
		if [ -f "$$dst" ]; then echo "  exists, left alone: $$dst"; \
		else cp "$$src" "$$dst"; echo "  created: $$dst"; fi; \
	done
	@echo ""
	@echo "Set JWT_SECRET_KEY in backend/.env — 'make secret' prints one."

.PHONY: secret
secret: ## Print a strong secret for JWT_SECRET_KEY
	@$(CLI) secret

.PHONY: device-info
device-info: ## Show which hardware (CPU / Apple MPS / CUDA) each model actually runs on
	@$(CLI) device-info

.PHONY: device-info-fast
device-info-fast: ## Same report, without loading the models (instant, no placement column)
	@$(CLI) device-info --no-load-models

# ── Infrastructure ────────────────────────────────────────────────

.PHONY: up
up: env ## Start the whole stack in Docker — migrated, seeded and indexed
	$(COMPOSE) up -d --build
	@echo ""
	@echo "Waiting for the API to report healthy (the first start loads two models)…"
	@until [ "$$(docker inspect --format '{{.State.Health.Status}}' $$($(COMPOSE) ps -q api) 2>/dev/null)" = "healthy" ]; do printf "."; sleep 3; done
	@echo " ready"
	@echo ""
	@echo "  Web   -> http://localhost:$${WEB_HOST_PORT:-5173}"
	@echo "  API   -> http://localhost:$${API_HOST_PORT:-8000}/docs"
	@echo ""
	@echo "  Accounts: make accounts        Ask it: 'cash transaction reporting threshold'"
	@echo ""
	@echo "  Only abstentions? No LLM is reachable. Run Ollama on the host,"
	@echo "  or start a containerised one with: make up-llm"

.PHONY: up-llm
up-llm: env ## Same, plus a containerised Ollama and its model pull (~4.7 GB)
	OLLAMA_HOST_OVERRIDE=http://ollama:11434 $(COMPOSE) --profile llm up -d --build
	@echo ""
	@echo "Pulling the model into the ollama volume. The first run takes a while."
	$(COMPOSE) --profile llm logs -f ollama-pull

.PHONY: up-db
up-db: ## Only Postgres and Redis — for running the backend from the host
	$(COMPOSE) up -d postgres redis
	@echo "Waiting for Postgres to report healthy…"
	@until [ "$$(docker inspect --format '{{.State.Health.Status}}' $$($(COMPOSE) ps -q postgres) 2>/dev/null)" = "healthy" ]; do printf "."; sleep 2; done
	@echo " ready"

.PHONY: accounts
accounts: ## List the demo accounts on the running stack
	@$(COMPOSE) exec -T api clauselens users list

.PHONY: shell
shell: ## A shell inside the running API container
	$(COMPOSE) exec api sh

.PHONY: cli
cli: ## Run a CLI command in the container: make cli c="health"
	$(COMPOSE) exec -T api clauselens $(c)

.PHONY: down
down: ## Stop the containers, keeping the data
	$(COMPOSE) down

.PHONY: nuke
nuke: ## Stop everything AND DELETE the database volume
	@echo "This deletes the database, the vector index and the audit trail."
	@read -p "Type 'yes' to confirm: " ok && [ "$$ok" = "yes" ]
	$(COMPOSE) down -v

.PHONY: logs
logs: ## Follow the container logs
	$(COMPOSE) logs -f --tail=100

# ── Database ──────────────────────────────────────────────────────

.PHONY: migrate
migrate: ## Apply database migrations
	cd backend && ../$(ALEMBIC) upgrade head

.PHONY: migrate-down
migrate-down: ## Roll back the most recent migration
	cd backend && ../$(ALEMBIC) downgrade -1

.PHONY: migration
migration: ## Generate a migration: make migration m="what changed"
	@test -n "$(m)" || (echo 'Usage: make migration m="what changed"' && exit 1)
	cd backend && ../$(ALEMBIC) revision --autogenerate -m "$(m)"

.PHONY: migrate-sql
migrate-sql: ## Print the migration SQL without applying it (for a DBA to review)
	cd backend && ../$(ALEMBIC) upgrade head --sql

.PHONY: seed
seed: ## Create the demo accounts (refuses when APP_ENV=production)
	$(CLI) users seed

.PHONY: psql
psql: ## Open a psql shell on the running database
	$(COMPOSE) exec postgres psql -U clauselens_app -d clauselens

# ── The pipeline ──────────────────────────────────────────────────

.PHONY: ingest
ingest: ## Index the corpus (incremental — unchanged documents are skipped)
	$(CLI) ingest

.PHONY: reingest
reingest: ## Clear the index and rebuild it
	$(CLI) ingest --reset

.PHONY: reindex
reindex: ## Re-embed everything after an embedding-model change
	$(CLI) reindex

.PHONY: ask
ask: ## Ask a question: make ask q="what is the threshold?"
	@test -n "$(q)" || (echo 'Usage: make ask q="your question"' && exit 1)
	$(CLI) ask "$(q)"

.PHONY: repl
repl: ## Interactive question prompt
	$(CLI) ask

.PHONY: compare
compare: ## Compare the retrievers: make compare q="Circular 26 of 2019"
	@test -n "$(q)" || (echo 'Usage: make compare q="your query"' && exit 1)
	$(CLI) compare "$(q)"

.PHONY: chunks
chunks: ## Browse indexed chunks (use this to write golden labels)
	$(CLI) chunks --limit 60

# ── Measurement ───────────────────────────────────────────────────

.PHONY: eval
eval: ## Retrieval evaluation — free, no LLM. Run this constantly.
	$(CLI) evaluate --out data/reports/eval-retrieval.json

.PHONY: eval-full
eval-full: ## Full evaluation with answer judging (spends inference)
	$(CLI) evaluate --full --out data/reports/eval-full.json

.PHONY: eval-gate
eval-gate: ## Evaluate and exit non-zero if a metric is below the gate
	$(CLI) evaluate --gate

.PHONY: ablation
ablation: ## Compare retrieval configurations, with significance tests
	$(CLI) ablation \
		--out data/reports/ablation.json \
		--markdown data/reports/ablation-table.md

.PHONY: golden
golden: ## Validate the golden labels against the live index
	$(CLI) golden validate

.PHONY: golden-sync
golden-sync: ## Import golden labels from JSONL into the database
	$(CLI) golden sync --direction file_to_db

.PHONY: golden-export
golden-export: ## Write the database's golden labels back to JSONL
	$(CLI) golden sync --direction db_to_file

.PHONY: audit
audit: ## Recompute the audit hash chain and report tampering
	$(CLI) audit verify

.PHONY: health
health: ## Check every dependency
	$(CLI) health

# ── Development servers ───────────────────────────────────────────

.PHONY: api
api: ## Run the API with reload
	cd backend && ../$(VENV)/bin/uvicorn src.main:app --reload --port 8000

.PHONY: web
web: ## Run the frontend dev server
	cd frontend && npm run dev

.PHONY: dev
dev: up migrate ## Bring up the infrastructure, then print how to start both servers
	@echo ""
	@echo "Infrastructure is up and migrated. Start the two servers in separate terminals:"
	@echo "    make api"
	@echo "    make web"
	@echo ""
	@echo "Then:  make seed && make ingest && make eval"

# ── Quality ───────────────────────────────────────────────────────

.PHONY: lint
lint: ## Lint both halves
	cd backend && ../$(RUFF) check src tests
	cd frontend && npm run lint

.PHONY: typecheck
typecheck: ## mypy over the backend package — blocking, zero errors expected
	cd backend && ../.venv/bin/mypy src

.PHONY: format
format: ## Format both halves
	cd backend && ../$(RUFF) format src tests scripts
	cd frontend && npm run format

.PHONY: format-check
format-check: ## Check formatting without changing anything
	cd backend && ../$(RUFF) format --check src tests
	cd frontend && npm run format:check

.PHONY: test
test: ## Backend unit tests (no database, no model, no network)
	cd backend && ../$(PYTEST) tests --ignore=tests/integration --ignore=tests/e2e -v

.PHONY: test-integration
test-integration: ## Backend integration tests (needs a live Postgres)
	cd backend && ../$(PYTEST) tests/integration -v

.PHONY: test-web
test-web: ## Frontend tests
	cd frontend && npm run test:run

.PHONY: test-e2e
test-e2e: ## Playwright end-to-end and accessibility specs (needs `make up`)
	cd frontend && npm run test:e2e

.PHONY: test-all
test-all: ## Every test, both halves (E2E excluded — it needs a live stack)
	cd backend && ../$(PYTEST) tests -v
	cd frontend && npm run test:run

.PHONY: check-env
check-env: ## Verify .env.example matches what the code reads
	$(PY) scripts/check_env_docs.py

.PHONY: check-docs
check-docs: ## Verify every relative link in the docs resolves
	$(PY) scripts/check_doc_links.py

.PHONY: check-build-context
check-build-context: ## Verify every Dockerfile COPY source is tracked by git
	$(PY) scripts/check_build_context.py

.PHONY: eval-config-check
eval-config-check: ## Verify evaluation/config/*.yaml against the metric registry
	PYTHONPATH=backend:. $(PY) -m evaluation.runners.offline --check-config

.PHONY: eval-offline
eval-offline: ## Run the free deterministic suite over captured samples (SAMPLES=<file.jsonl>)
	PYTHONPATH=backend:. $(PY) -m evaluation.runners.offline --samples $(SAMPLES)

.PHONY: check-palette
check-palette: ## Re-run the six chart-palette checks (OKLab, no dependencies)
	cd frontend && npm run validate:palette

.PHONY: audit-python
audit-python: ## Known CVEs in the installed Python packages, plus bandit
	$(PY) -m pip install -q pip-audit bandit
	$(PY) -m pip_audit --progress-spinner off
	cd backend && ../$(PY) -m bandit -r src -ll -ii

.PHONY: audit-node
audit-node: ## Known CVEs in the frontend dependency tree
	cd frontend && npm audit --audit-level=high

.PHONY: audit-deps
audit-deps: audit-python audit-node ## Every dependency and static security scan CI runs
	@echo ""
	@echo "✓ Scans complete. Accepted findings and their reasons: SECURITY.md"

.PHONY: observability-up
observability-up: ## Prometheus + Grafana against the running stack
	$(COMPOSE) --profile observability up -d prometheus grafana
	@echo ""
	@echo "  Grafana    http://localhost:3000  (anonymous viewer, dashboard provisioned)"
	@echo "  Prometheus http://localhost:9090"
	@echo ""

.PHONY: observability-down
observability-down: ## Stop Prometheus and Grafana, keeping their data
	$(COMPOSE) --profile observability stop prometheus grafana

.PHONY: loadtest
loadtest: ## Concurrency measurement (needs `make up`). C=<concurrent> N=<requests> E=ask|retrieve
	$(PY) scripts/loadtest.py \
		--endpoint $(or $(E),retrieve) \
		--concurrency $(or $(C),10) \
		--requests $(or $(N),100)

.PHONY: screenshots
screenshots: ## Recapture every screen into docs/screenshots/ (needs `make up`)
	cd frontend && npm run screenshots

.PHONY: screenshots-roles
screenshots-roles: ## Recapture the role-by-role control gallery (needs `make up` and DEMO_PASSWORD)
	cd frontend && npm run screenshots:roles

.PHONY: verify
verify: format-check lint typecheck test check-env check-docs check-build-context eval-config-check check-palette build-web ## Everything CI runs
	@echo ""
	@echo "✓ All checks passed."

# ── Build and deploy ──────────────────────────────────────────────

.PHONY: build-web
build-web: ## Build the frontend bundle
	cd frontend && npm run build

.PHONY: build
build: ## Build both container images
	$(COMPOSE) build

.PHONY: serve
serve: ## Run the whole stack in containers
	$(COMPOSE) up -d
	@echo ""
	@echo "  web  http://localhost:$${WEB_HOST_PORT:-5173}"
	@echo "  api  http://localhost:$${API_HOST_PORT:-8000}/docs"

.PHONY: serve-llm
serve-llm: ## Run the stack including a containerised Ollama
	$(COMPOSE) --profile llm up -d

# ── Demo ──────────────────────────────────────────────────────────

.PHONY: demo
demo: up-db migrate seed reingest golden eval ## Host-side: from nothing to measured numbers
	@echo ""
	@echo "  Measured, end to end. Now try:"
	@echo "    make compare q='Circular 26 of 2019'   # the hybrid-retrieval argument"
	@echo "    make ablation                           # which choices earned their place"
	@echo "    make eval-full                          # answer quality (spends inference)"

# ── Housekeeping ──────────────────────────────────────────────────
#
#  Both targets below delete files. They name explicit, project-relative
#  paths and never interpolate a variable into a deletion, so neither can
#  widen beyond this repository.

.PHONY: clean
clean: ## Remove build artefacts and caches (keeps the embedding cache)
	find . -type d -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -prune -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .ruff_cache -prune -exec rm -rf {} + 2>/dev/null || true
	rm -f backend/.coverage backend/coverage.xml
	rm -rf backend/htmlcov frontend/dist frontend/coverage
	@echo "Cleaned. The embedding cache and .chroma were left alone — 'make clean-cache' removes those."

.PHONY: clean-cache
clean-cache: ## Remove the embedding cache and the Chroma directory
	rm -rf ./.cache ./.chroma
	@echo "Removed. The next ingestion will re-embed from scratch."
