"""Single source of truth for configuration.

Design rule enforced across the whole codebase: **nothing reads
``os.environ`` except this module.** Every setting is declared here with a
type, a default and — where the value can silently corrupt a result — a
validator that refuses to start.

Why that strictness matters in this project specifically: a RAG answer is
only as trustworthy as the configuration that produced it. If
``EMBEDDING_DIM`` disagrees with the stored vectors, similarity scores
become meaningless numbers rather than an error, and the system keeps
answering confidently. Failing on boot is the cheaper failure.

কেন এত কঠোর: এই প্রজেক্টে ভুল কনফিগ মানে ভুল উত্তর — কিন্তু সেই ভুল কোনো
error দেখায় না, শুধু ভুল উত্তর দেয়। তাই boot-এর সময়েই ধরা পড়া ভালো।

Layout mirrors ``backend/.env.example`` section for section, so the file
and its documentation never drift apart.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from functools import cached_property, lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# ── Path anchors ──────────────────────────────────────────────────────
# This file lives at backend/src/config.py, so `backend/` is two parents
# up and the repository root is three. Anchoring to the file rather than
# to the process working directory means `python scripts/ask.py` and
# `uvicorn ...` launched from different directories resolve to the same
# corpus, the same data directory and the same .env.
#
# পথ ফাইল থেকে গোনা হয়, process কোথা থেকে চালানো হলো তা থেকে নয় — তাই
# যেকোনো ডিরেক্টরি থেকে চালালেও একই corpus পাওয়া যায়।
_THIS_FILE = Path(__file__).resolve()
BACKEND_DIR = _THIS_FILE.parents[1]
REPO_ROOT = _THIS_FILE.parents[2]

LLMProvider = Literal["ollama", "gemini", "openai", "anthropic", "echo"]
EmbeddingProvider = Literal["local", "openai", "gemini", "hash"]
VectorStoreKind = Literal["pgvector", "memory", "chroma"]
SparseRetriever = Literal["bm25", "postgres_fts"]
ChunkingStrategy = Literal["fixed", "recursive", "section"]
QueryRewriteStrategy = Literal["none", "expand", "hyde"]
Tier = Literal["free", "paid"]
#: Ollama GPU preference. Not a choice between Metal and CUDA — the host
#: and the Ollama build decide that. See backend/.env.example §21b.
LLMAccelerator = Literal["auto", "gpu", "cpu"]


@dataclass(frozen=True, slots=True)
class LLMSpec:
    """A fully resolved LLM target.

    Produced by :meth:`Settings.generator_spec` and
    :meth:`Settings.judge_spec`. Frozen because it is recorded verbatim
    alongside every evaluation result: an eval row must state which model
    produced it, and that record must not be mutable afterwards.
    """

    provider: LLMProvider
    model: str
    tier: Tier
    temperature: float
    max_tokens: int
    timeout_seconds: int
    max_retries: int
    role: Literal["generator", "judge"]

    @property
    def label(self) -> str:
        """Stable, human-readable identifier, e.g. ``ollama:llama3.1:8b``."""
        return f"{self.provider}:{self.model}"


class Settings(BaseSettings):
    """Validated application configuration.

    Instantiated exactly once through :func:`get_settings`.
    """

    model_config = SettingsConfigDict(
        # backend/.env is the service's own file. The root .env belongs to
        # docker compose and deliberately holds no application config.
        env_file=(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── 1. Branding / identity ───────────────────────────────────────
    app_name: str = "ClauseLens"
    app_long_name: str = "ClauseLens — Banking Compliance RAG"
    app_short_name: str = "ClauseLens"
    app_tagline: str = "Every answer cites its source, or says it does not know."
    org_name: str = "Demo Financial Institution"
    org_short_name: str = "DFI"
    author_name: str = "MD Shifullah"
    author_github_url: str = "https://github.com/shown440"
    author_linkedin_url: str = "https://www.linkedin.com/in/shown440/"
    repo_url: str = "https://github.com/shown440/banking-compliance-rag-eval"
    support_email: str = "noreply@example.com"

    # ── 2. Jurisdiction / regulatory context ─────────────────────────
    jurisdiction: str = "Bangladesh"
    regulator_name: str = "BFIU"
    regulator_long_name: str = "Bangladesh Financial Intelligence Unit"
    currency_code: str = "BDT"
    currency_symbol: str = "৳"
    display_timezone: str = "Asia/Dhaka"

    # ── 3. Runtime ───────────────────────────────────────────────────
    app_env: Literal["development", "test", "staging", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    log_format: Literal["console", "json"] = "console"
    api_v1_prefix: str = "/api/v1"
    cors_allow_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    enable_api_docs: bool = True
    max_request_body_mb: int = 32
    #: Ceiling for ONE uploaded document, enforced while reading rather
    #: than from the Content-Length header. Much smaller than the request
    #: ceiling above: a regulatory circular is tens of kilobytes, and a
    #: 32 MB "circular" is a mistake or an attack, not a document.
    max_upload_mb: int = 8

    # ── 4. PostgreSQL ────────────────────────────────────────────────
    postgres_host: str = "localhost"
    postgres_port: int = 5433
    postgres_db: str = "clauselens"
    postgres_user: str = "clauselens_app"
    postgres_password: str = "change_me_in_local_env"
    postgres_schema_core: str = "rag_core"
    postgres_schema_eval: str = "rag_eval"
    postgres_schema_auth: str = "rag_auth"
    postgres_schema_audit: str = "rag_audit"
    db_pool_size: int = 10
    db_max_overflow: int = 10
    db_pool_timeout_seconds: int = 30
    db_pool_recycle_seconds: int = 1800
    db_echo_sql: bool = False
    db_statement_timeout_ms: int = 30_000

    # ── 5. Redis ─────────────────────────────────────────────────────
    redis_enabled: bool = True
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_password: str = ""
    redis_db_cache: int = 0
    #: A separate logical database from the answer cache, so flushing the
    #: cache cannot reset everyone's rate-limit counters — which would
    #: turn a cache-clearing operation into a way to bypass the limiter.
    redis_db_rate_limit: int = 1
    answer_cache_ttl_seconds: int = 3600
    embedding_cache_ttl_seconds: int = 604_800

    # ── 6. Authentication ────────────────────────────────────────────
    jwt_secret_key: str = ""
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "clauselens"
    jwt_audience: str = "clauselens-web"
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 7
    argon2_time_cost: int = 3
    argon2_memory_cost_kib: int = 65_536
    argon2_parallelism: int = 4
    login_max_attempts: int = 5
    login_lockout_minutes: int = 15
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    cookie_domain: str = ""

    demo_admin_email: str = "admin@example.com"
    demo_admin_password: str = "ChangeMe#2026"
    demo_reviewer_email: str = "reviewer@example.com"
    demo_reviewer_password: str = "ChangeMe#2026"
    demo_analyst_email: str = "analyst@example.com"
    demo_analyst_password: str = "ChangeMe#2026"
    demo_viewer_email: str = "viewer@example.com"
    demo_viewer_password: str = "ChangeMe#2026"

    # ── 7. Rate limiting ─────────────────────────────────────────────
    rate_limit_enabled: bool = True
    rate_limit_default_per_minute: int = 120
    rate_limit_login_per_minute: int = 10
    rate_limit_ask_per_minute: int = 20
    rate_limit_ingest_per_minute: int = 4
    rate_limit_eval_per_hour: int = 10

    # ── 8. Corpus & data paths ───────────────────────────────────────
    corpus_dir: str = "../data/corpus"
    golden_path: str = "../data/golden/questions.jsonl"
    reports_dir: str = "../data/reports"
    max_document_mb: int = 64
    supported_extensions: str = ".pdf,.txt,.md"

    # ── 9. Chunking ──────────────────────────────────────────────────
    chunking_strategy: ChunkingStrategy = "section"
    chunk_size: int = Field(default=800, ge=100, le=8000)
    chunk_overlap: int = Field(default=120, ge=0)
    section_max_chars: int = Field(default=1600, ge=200)
    min_chunk_chars: int = Field(default=80, ge=0)

    # ── 10. Embeddings ───────────────────────────────────────────────
    embedding_provider: EmbeddingProvider = "local"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dim: int = Field(default=384, ge=8, le=4096)
    embedding_batch_size: int = Field(default=32, ge=1)
    embedding_cache_enabled: bool = True
    embedding_cache_dir: str = "../.cache/embeddings"
    openai_embedding_model: str = "text-embedding-3-small"
    gemini_embedding_model: str = "text-embedding-004"

    # ── 11. Reranking ────────────────────────────────────────────────
    use_rerank: bool = True
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    reranker_batch_size: int = Field(default=16, ge=1)
    rerank_normalise_scores: bool = True

    # ── 12. Vector store ─────────────────────────────────────────────
    vector_store: VectorStoreKind = "pgvector"
    pgvector_hnsw_m: int = Field(default=16, ge=2, le=100)
    pgvector_hnsw_ef_construction: int = Field(default=64, ge=4, le=1000)
    pgvector_hnsw_ef_search: int = Field(default=100, ge=1, le=1000)
    pgvector_distance: Literal["cosine", "l2", "inner_product"] = "cosine"
    chroma_path: str = "../.chroma"
    collection_name: str = "compliance"

    # ── 13. Retrieval ────────────────────────────────────────────────
    use_hybrid: bool = True
    retrieval_top_k: int = Field(default=20, ge=1, le=500)
    final_top_k: int = Field(default=5, ge=1, le=50)
    rrf_k: int = Field(default=60, ge=1)
    sparse_retriever: SparseRetriever = "bm25"
    postgres_fts_language: str = "english"
    use_mmr: bool = False
    mmr_lambda: float = Field(default=0.7, ge=0.0, le=1.0)
    #: Query-side rewriting before retrieval. ``none`` by default because
    #: ``hyde`` costs a full generation per query and can reduce recall on
    #: exact-reference questions — both are measured in the ablation study
    #: rather than assumed.
    query_rewrite: QueryRewriteStrategy = "none"
    hyde_max_tokens: int = Field(default=160, ge=32, le=1024)

    # ── 14. Generation, citations, abstention ────────────────────────
    min_context_score: float = Field(default=0.25, ge=0.0, le=1.0)
    strict_citation_validation: bool = True
    require_at_least_one_citation: bool = True
    max_context_chars: int = Field(default=12_000, ge=500)
    answer_max_words: int = Field(default=320, ge=20)
    #: Send the draft answer to the browser piece by piece as the model
    #: produces it. OFF by default, and that default is a judgement about
    #: this application rather than about streaming: nothing is validated
    #: until the answer is complete — citation markers cannot be resolved
    #: and a monetary figure cannot be checked against the retrieved
    #: context — so streamed text is unverified, and the unverified part
    #: is exactly the part a compliance reader would act on. With it off,
    #: `/ask/stream` still reports each stage and the retrieved passages
    #: as they happen, which is most of the perceived speed, and shows
    #: nothing of the answer until it has passed every check.
    #: ডিফল্টে বন্ধ: পুরো উত্তর তৈরি না হলে citation বা টাকার অঙ্ক যাচাই
    #: করা যায় না, আর যাচাই না করা অংশটাই পাঠক কাজে লাগান। বন্ধ থাকলেও
    #: প্রতিটা ধাপ আর passage সঙ্গে সঙ্গে দেখা যায়।
    stream_answer_tokens: bool = False

    # ── 15. Generator LLM ────────────────────────────────────────────
    llm_enabled: bool = True
    llm_provider: LLMProvider = "ollama"
    llm_tier: Tier = "free"
    llm_temperature: float = Field(default=0.1, ge=0.0, le=2.0)
    llm_max_tokens: int = Field(default=1200, ge=64)
    llm_timeout_seconds: int = Field(default=180, ge=5)
    llm_max_retries: int = Field(default=2, ge=0, le=10)
    llm_retry_backoff_seconds: float = Field(default=2.0, ge=0.0)
    llm_fallback_provider: str = ""

    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"
    ollama_keep_alive: str = "5m"
    ollama_num_ctx: int = 8192

    gemini_api_key: str = ""
    gemini_model_free: str = "gemini-2.0-flash"
    gemini_model_paid: str = "gemini-2.5-pro"

    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model_free: str = "gpt-4o-mini"
    openai_model_paid: str = "gpt-4o"

    anthropic_api_key: str = ""
    anthropic_model_free: str = "claude-haiku-5-5"
    anthropic_model_paid: str = "claude-opus-5-5"

    # ── 16. Judge LLM ────────────────────────────────────────────────
    judge_enabled: bool = True
    judge_provider: str = ""  # blank → reuse llm_provider
    judge_tier: Tier = "free"
    judge_model: str = ""  # blank → tier default for the judge provider
    judge_temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    judge_max_tokens: int = Field(default=800, ge=64)
    judge_timeout_seconds: int = Field(default=180, ge=5)
    judge_samples: int = Field(default=1, ge=1, le=9)

    # ── 17. Cost guard ───────────────────────────────────────────────
    cost_guard_enabled: bool = True
    max_spend_usd_per_run: float = Field(default=1.0, ge=0.0)
    price_openai_gpt_4o_mini_in: float = 0.15
    price_openai_gpt_4o_mini_out: float = 0.60
    price_openai_gpt_4o_in: float = 2.50
    price_openai_gpt_4o_out: float = 10.00
    price_anthropic_haiku_in: float = 1.00
    price_anthropic_haiku_out: float = 5.00
    price_anthropic_opus_in: float = 15.00
    price_anthropic_opus_out: float = 75.00
    price_gemini_flash_in: float = 0.10
    price_gemini_flash_out: float = 0.40
    price_gemini_pro_in: float = 1.25
    price_gemini_pro_out: float = 10.00

    # ── 18. Evaluation harness ───────────────────────────────────────
    eval_recall_ceiling_k: int = Field(default=10, ge=1)
    eval_bootstrap_enabled: bool = True
    eval_bootstrap_samples: int = Field(default=2000, ge=100, le=100_000)
    eval_confidence_level: float = Field(default=0.95, gt=0.5, lt=1.0)
    eval_significance_test: bool = True
    eval_permutation_samples: int = Field(default=5000, ge=100, le=200_000)
    eval_significance_alpha: float = Field(default=0.05, gt=0.0, lt=0.5)
    eval_random_seed: int = 42
    eval_persist_runs: bool = True
    eval_gate_enabled: bool = False
    eval_gate_min_recall_at_5: float = 0.70
    eval_gate_min_mrr: float = 0.60
    eval_gate_min_faithfulness: float = 0.80
    eval_gate_min_citation_accuracy: float = 0.70

    # ── 19. Audit ────────────────────────────────────────────────────
    audit_enabled: bool = True
    audit_record_question_text: bool = True
    audit_retention_days: int = 2555

    # ── 20. Synthetic corpus ─────────────────────────────────────────
    synthetic_corpus_banner: bool = True
    synthetic_seed: int = 42

    # ── 21. Compute / accelerator ────────────────────────────────────
    #: Device for the in-process PyTorch models (embedder + reranker).
    #: A real choice: "auto" | "cpu" | "mps" | "cuda" | "cuda:N".
    #: Not a Literal, because "cuda:1" is valid and open-ended; validated
    #: by _torch_device_is_known below.
    torch_device: str = "auto"
    torch_threads: int | None = None
    torch_rerank_batch_size: int | None = None
    #: Ollama GPU preference, sent as per-request options.
    llm_accelerator: LLMAccelerator = "auto"
    llm_gpu_layers: int | None = None
    llm_main_gpu: int = 0
    llm_cpu_threads: int | None = None

    # ── 22. Observability ────────────────────────────────────────────
    #: Prometheus exposition at GET /api/v1/metrics. On by default: the
    #: series below carry no question text, no user identity and no
    #: document content, only counts and durations, so there is nothing
    #: in them a compliance officer would object to publishing.
    #:
    #: Prometheus metric শুধু গণনা আর সময় — কোনো প্রশ্নের লেখা, ব্যবহারকারীর
    #: পরিচয় বা নথির অংশ এতে যায় না।
    metrics_enabled: bool = True
    #: When set, /metrics requires `Authorization: Bearer <token>`.
    #: Empty means the endpoint is open to anyone who can reach the API,
    #: which is correct behind a private network and wrong on the public
    #: internet — the production validator below refuses the empty value
    #: when metrics are enabled in production.
    metrics_token: str = ""
    #: Route templates excluded from the HTTP series. Health is polled
    #: every fifteen seconds by Docker and would dominate the counters.
    metrics_exclude_paths: str = "/api/v1/health,/api/v1/metrics"

    #: OpenTelemetry tracing. Off by default and behind the optional
    #: `otel` extra, so the base install stays small and an operator who
    #: wants traces opts in deliberately.
    tracing_enabled: bool = False
    otel_service_name: str = "clauselens-api"
    otel_exporter_otlp_endpoint: str = "http://localhost:4318/v1/traces"
    #: 1.0 traces everything. Sampling matters only under load; at this
    #: scale the honest default is to keep every span.
    otel_sample_ratio: float = 1.0

    # ══ Validators ═══════════════════════════════════════════════════

    @field_validator("cors_allow_origins")
    @classmethod
    def _no_wildcard_origin(cls, v: str) -> str:
        """Reject ``*``.

        The refresh token travels as a cookie, and a wildcard origin with
        credentials is both forbidden by browsers and a genuine security
        hole. Better to fail here than to debug a silent CORS failure.
        """
        if "*" in v:
            raise ValueError(
                "CORS_ALLOW_ORIGINS must list exact origins; '*' is unsafe "
                "because credentials are sent as cookies."
            )
        return v

    @field_validator("torch_device")
    @classmethod
    def _torch_device_is_known(cls, v: str) -> str:
        """Reject a device string that is not a shape PyTorch accepts.

        Catches a typo at boot instead of at first model load. Whether the
        device actually EXISTS cannot be checked here — that needs torch
        imported, which costs seconds — so availability is verified lazily
        in ``resolve_torch_device()`` and falls back loudly.

        টাইপো boot-এই ধরা পড়ে। device সত্যিই আছে কি না সেটা পরে যাচাই হয়,
        কারণ তার জন্য torch import করতে হয় — যেটা ধীর।
        """
        value = v.strip().lower()
        if value in {"auto", "cpu", "mps", "cuda"}:
            return value
        # "cuda:0", "cuda:1", … on a multi-GPU host.
        if value.startswith("cuda:") and value.split(":", 1)[1].isdigit():
            return value
        raise ValueError(
            f"TORCH_DEVICE={v!r} is not recognised. Valid: auto, cpu, mps, "
            "cuda, or cuda:N for a specific GPU."
        )

    @model_validator(mode="after")
    def _overlap_below_size(self) -> Settings:
        """Overlap >= size would make the chunker loop forever."""
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError(
                f"CHUNK_OVERLAP ({self.chunk_overlap}) must be smaller than "
                f"CHUNK_SIZE ({self.chunk_size}); otherwise the sliding "
                "window never advances."
            )
        return self

    @model_validator(mode="after")
    def _final_k_within_candidates(self) -> Settings:
        """Reranking cannot return more chunks than were retrieved."""
        if self.final_top_k > self.retrieval_top_k:
            raise ValueError(
                f"FINAL_TOP_K ({self.final_top_k}) exceeds RETRIEVAL_TOP_K "
                f"({self.retrieval_top_k}); the reranker would have nothing "
                "to choose from."
            )
        return self

    @model_validator(mode="after")
    def _secrets_present_in_production(self) -> Settings:
        """Refuse to boot a production deployment on demo credentials.

        This is the check that stops a copy-pasted .env from reaching a
        public URL with a guessable JWT key and the default DB password.
        """
        if self.app_env != "production":
            return self

        problems: list[str] = []
        if len(self.jwt_secret_key) < 32:
            problems.append("JWT_SECRET_KEY must be >= 32 chars (run `make secret`)")
        if self.postgres_password in {"", "change_me_in_local_env", "postgres"}:
            problems.append("POSTGRES_PASSWORD is still the placeholder")
        if self.enable_api_docs:
            problems.append("ENABLE_API_DOCS must be false in production")
        if not self.cookie_secure:
            problems.append("COOKIE_SECURE must be true behind HTTPS")
        if "ChangeMe" in self.demo_admin_password:
            problems.append("DEMO_* passwords must be removed or changed in production")
        if self.metrics_enabled and not self.metrics_token:
            # An open /metrics endpoint tells an unauthenticated caller the
            # request rate, the error rate and the abstention rate of a
            # production compliance system. None of it is customer data,
            # all of it is operational intelligence.
            problems.append(
                "METRICS_TOKEN must be set when METRICS_ENABLED is true in "
                "production, or set METRICS_ENABLED=false"
            )
        if problems:
            raise ValueError("Refusing to start in production:\n  - " + "\n  - ".join(problems))
        return self

    @model_validator(mode="after")
    def _provider_credentials_present(self) -> Settings:
        """A selected cloud provider without its key is a boot-time error.

        Otherwise the failure surfaces as a 500 on the first question a
        user asks, which is a much worse place to discover it.
        """
        needs_key = {
            "gemini": ("GEMINI_API_KEY", self.gemini_api_key),
            "openai": ("OPENAI_API_KEY", self.openai_api_key),
            "anthropic": ("ANTHROPIC_API_KEY", self.anthropic_api_key),
        }
        # Typed as str, not LLMProvider: the judge and fallback fields are
        # free-form strings and this set is only used for membership.
        selected: set[str] = {self.llm_provider}
        if self.judge_enabled:
            selected.add(self.effective_judge_provider)
        if self.llm_fallback_provider:
            selected.add(self.llm_fallback_provider)

        missing = [
            env_name
            for provider, (env_name, value) in needs_key.items()
            if provider in selected and not value.strip()
        ]
        if missing and self.llm_enabled:
            raise ValueError(
                "Selected LLM provider(s) need credentials that are not set: "
                + ", ".join(sorted(set(missing)))
                + ". Either set them in backend/.env or switch LLM_PROVIDER "
                "to 'ollama' (local, free) or 'echo' (offline stub)."
            )
        return self

    # ══ Derived values ═══════════════════════════════════════════════

    @cached_property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_allow_origins.split(",") if o.strip()]

    @cached_property
    def metrics_excluded_paths(self) -> frozenset[str]:
        """Route templates kept out of the HTTP series.

        A set, not a list: this is consulted on every single request, and
        membership in a frozenset is constant time.
        """
        return frozenset(p.strip() for p in self.metrics_exclude_paths.split(",") if p.strip())

    @cached_property
    def supported_extension_set(self) -> set[str]:
        return {
            e.strip().lower() if e.strip().startswith(".") else f".{e.strip().lower()}"
            for e in self.supported_extensions.split(",")
            if e.strip()
        }

    @cached_property
    def database_url(self) -> str:
        """SQLAlchemy URL for psycopg 3 (the ``psycopg`` driver name)."""
        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @cached_property
    def database_url_safe(self) -> str:
        """Same URL with the password masked, for logs and /health."""
        return (
            f"postgresql+psycopg://{self.postgres_user}:***"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @cached_property
    def redis_url(self) -> str:
        return self._redis_url(self.redis_db_cache)

    @cached_property
    def redis_rate_limit_url(self) -> str:
        return self._redis_url(self.redis_db_rate_limit)

    def _redis_url(self, db: int) -> str:
        auth = f":{self.redis_password}@" if self.redis_password else ""
        return f"redis://{auth}{self.redis_host}:{self.redis_port}/{db}"

    @cached_property
    def all_schemas(self) -> tuple[str, ...]:
        return (
            self.postgres_schema_core,
            self.postgres_schema_eval,
            self.postgres_schema_auth,
            self.postgres_schema_audit,
        )

    # ── Path resolution ──────────────────────────────────────────────

    def _resolve(self, raw: str) -> Path:
        """Resolve a configured path.

        Relative paths are interpreted against ``backend/`` (where the
        process conceptually lives), so the shipped default
        ``../data/corpus`` points at the repository's data directory from
        anywhere — a script run from the repo root and a uvicorn process
        started inside ``backend/`` agree on the same location.
        """
        p = Path(raw).expanduser()
        return p if p.is_absolute() else (BACKEND_DIR / p).resolve()

    @cached_property
    def corpus_path(self) -> Path:
        return self._resolve(self.corpus_dir)

    @cached_property
    def golden_file(self) -> Path:
        return self._resolve(self.golden_path)

    @cached_property
    def reports_path(self) -> Path:
        return self._resolve(self.reports_dir)

    @cached_property
    def embedding_cache_path(self) -> Path:
        return self._resolve(self.embedding_cache_dir)

    @cached_property
    def chroma_dir(self) -> Path:
        return self._resolve(self.chroma_path)

    # ── LLM resolution ───────────────────────────────────────────────

    @property
    def effective_judge_provider(self) -> LLMProvider:
        """The judge provider, falling back to the generator's."""
        return (self.judge_provider or self.llm_provider).strip()  # type: ignore[return-value]

    def model_for(self, provider: str, tier: Tier) -> str:
        """Resolve ``(provider, tier)`` to a concrete model name.

        Ollama has no tiers — a local model costs nothing either way — so
        it returns the single configured model. Cloud providers read the
        ``*_MODEL_FREE`` / ``*_MODEL_PAID`` pair, which is what makes
        "run the cheap model while developing, the strong one for the
        published numbers" a one-line change.
        """
        table: dict[str, dict[str, str]] = {
            "ollama": {"free": self.ollama_model, "paid": self.ollama_model},
            "gemini": {"free": self.gemini_model_free, "paid": self.gemini_model_paid},
            "openai": {"free": self.openai_model_free, "paid": self.openai_model_paid},
            "anthropic": {
                "free": self.anthropic_model_free,
                "paid": self.anthropic_model_paid,
            },
            "echo": {"free": "echo-stub", "paid": "echo-stub"},
        }
        if provider not in table:
            raise ValueError(f"Unknown LLM provider '{provider}'. Valid: {sorted(table)}")
        return table[provider][tier]

    @property
    def generator_spec(self) -> LLMSpec:
        """The LLM that answers user questions."""
        return LLMSpec(
            provider=self.llm_provider,
            model=self.model_for(self.llm_provider, self.llm_tier),
            tier=self.llm_tier,
            temperature=self.llm_temperature,
            max_tokens=self.llm_max_tokens,
            timeout_seconds=self.llm_timeout_seconds,
            max_retries=self.llm_max_retries,
            role="generator",
        )

    @property
    def judge_spec(self) -> LLMSpec:
        """The LLM that grades answers — never the one that writes them.

        ``JUDGE_MODEL`` overrides the tier default so you can point the
        judge at a different model family without touching the generator.
        """
        provider = self.effective_judge_provider
        model = self.judge_model.strip() or self.model_for(provider, self.judge_tier)
        return LLMSpec(
            provider=provider,
            model=model,
            tier=self.judge_tier,
            temperature=self.judge_temperature,
            max_tokens=self.judge_max_tokens,
            timeout_seconds=self.judge_timeout_seconds,
            max_retries=self.llm_max_retries,
            role="judge",
        )

    @property
    def judge_is_independent(self) -> bool:
        """True when the judge is a different model from the generator.

        Surfaced on ``/health`` and printed by the eval scripts, because a
        faithfulness score produced by self-grading deserves an asterisk
        and the README promises to show it.
        """
        return self.judge_spec.label != self.generator_spec.label

    @property
    def is_zero_cost(self) -> bool:
        """True when no selected provider can bill you."""
        free_providers = {"ollama", "echo"}
        used = {self.llm_provider, self.effective_judge_provider}
        local_embeddings = self.embedding_provider in {"local", "hash"}
        return used <= free_providers and local_embeddings

    # ── Fingerprint ──────────────────────────────────────────────────

    # ── Compute ──────────────────────────────────────────────────────

    def resolve_torch_device(self) -> str | None:
        """The device to hand sentence-transformers, verified available.

        Returns ``None`` for ``auto``, which lets sentence-transformers do
        its own detection — it already prefers CUDA, then MPS, then CPU,
        and reimplementing that would only add a way to disagree with it.

        An explicitly requested device that is NOT available falls back to
        CPU **with a warning**, never silently. A benchmark that quietly
        ran on different hardware than it claims is a wrong benchmark, and
        on a shared machine that is exactly the mistake that gets made.

        চাওয়া device না থাকলে চুপচাপ বদলায় না — warning দিয়ে CPU-তে নামে।
        নইলে ভুল হার্ডওয়্যারে চালানো মাপকে ঠিক মনে হতো।

        Imports torch lazily: a process that only reads configuration — the
        CLI printing --help, a health probe — must not pay for it.
        """
        requested = self.torch_device
        if requested == "auto":
            return None

        try:
            import torch
        except ImportError:
            # The [local] extra is absent, so no torch model will load
            # anyway. Whoever selected a device gets told it was ignored.
            _log_compute(
                "TORCH_DEVICE=%s ignored: PyTorch is not installed "
                "(install the [local] extra, or set EMBEDDING_PROVIDER=hash).",
                requested,
            )
            return None

        if requested == "cpu":
            return "cpu"

        if requested == "mps":
            available = bool(
                getattr(torch.backends, "mps", None) and torch.backends.mps.is_available()
            )
            if available:
                return "mps"
            _log_compute(
                "TORCH_DEVICE=mps requested, but Apple Silicon MPS is not "
                "available on this host — falling back to CPU. Metrics and "
                "latency below describe CPU, not a GPU."
            )
            return "cpu"

        # cuda, or cuda:N
        if not torch.cuda.is_available():
            _log_compute(
                "TORCH_DEVICE=%s requested, but no usable CUDA device is "
                "available — falling back to CPU. Metrics and latency below "
                "describe CPU, not a GPU.",
                requested,
            )
            return "cpu"

        if ":" in requested:
            index = int(requested.split(":", 1)[1])
            count = torch.cuda.device_count()
            if index >= count:
                _log_compute(
                    "TORCH_DEVICE=%s requested, but this host has %d CUDA "
                    "device(s) (valid: cuda:0 to cuda:%d) — using cuda:0.",
                    requested,
                    count,
                    max(count - 1, 0),
                )
                return "cuda:0"
        return requested

    @property
    def effective_rerank_batch_size(self) -> int:
        """Rerank batch size, with the accelerator override applied.

        A GPU is idle at batch size 1, so a larger batch is the cheapest
        speed-up on an accelerator — and the fastest route to an
        out-of-memory error on a small card. Hence a separate knob rather
        than raising the CPU default for everyone.
        """
        return self.torch_rerank_batch_size or self.reranker_batch_size

    def ollama_compute_options(self) -> dict[str, int]:
        """Per-request Ollama options for the accelerator settings.

        Sent on every call, so a change takes effect on the next request —
        no Ollama restart and no container rebuild.

        Only non-default values are included: Ollama's own defaults are
        better than anything guessed here, and sending ``num_gpu`` when
        the operator asked for ``auto`` would override a decision the
        runtime is better placed to make.

        শুধু যেগুলো সত্যিই বদলানো হয়েছে, সেগুলোই পাঠানো হয় — "auto" মানে
        Ollama-কেই সিদ্ধান্ত নিতে দেওয়া, আমাদের অনুমান চাপিয়ে দেওয়া নয়।
        """
        options: dict[str, int] = {}

        # An explicit layer count wins over the coarse preference.
        if self.llm_gpu_layers is not None:
            options["num_gpu"] = self.llm_gpu_layers
        elif self.llm_accelerator == "cpu":
            options["num_gpu"] = 0
        elif self.llm_accelerator == "gpu":
            # 999, not a real layer count: Ollama clamps it to the model's
            # depth and fails over to CPU for whatever will not fit.
            options["num_gpu"] = 999

        if self.llm_main_gpu:
            options["main_gpu"] = self.llm_main_gpu
        if self.llm_cpu_threads is not None:
            options["num_thread"] = self.llm_cpu_threads

        return options

    def retrieval_fingerprint(self) -> dict[str, object]:
        """Every setting that can change a retrieval result.

        Hashed into the answer cache key and stored on each eval run. Two
        consequences, both deliberate:

        1. Changing any retrieval setting invalidates cached answers, so
           you are never shown an answer produced by a configuration you
           have since edited.
        2. An eval row carries the exact configuration that produced it,
           which is what makes two runs comparable at all.
        """
        return {
            "chunking_strategy": self.chunking_strategy,
            "chunk_size": self.chunk_size,
            "chunk_overlap": self.chunk_overlap,
            "section_max_chars": self.section_max_chars,
            "min_chunk_chars": self.min_chunk_chars,
            "embedding_provider": self.embedding_provider,
            "embedding_model": self.embedding_model,
            "embedding_dim": self.embedding_dim,
            "vector_store": self.vector_store,
            "use_hybrid": self.use_hybrid,
            "sparse_retriever": self.sparse_retriever,
            "rrf_k": self.rrf_k,
            "retrieval_top_k": self.retrieval_top_k,
            "final_top_k": self.final_top_k,
            "use_rerank": self.use_rerank,
            "reranker_model": self.reranker_model if self.use_rerank else None,
            "use_mmr": self.use_mmr,
            "mmr_lambda": self.mmr_lambda if self.use_mmr else None,
            "min_context_score": self.min_context_score,
            # A rewritten query is a different query, so a cached answer
            # produced without rewriting must not be served once it is on.
            "query_rewrite": self.query_rewrite,
            "hyde_max_tokens": self.hyde_max_tokens if self.query_rewrite == "hyde" else None,
        }


def _log_compute(message: str, *args: object) -> None:
    """Warn about a device fallback.

    Uses the stdlib logger directly rather than ``core.logging``, because
    ``core.logging`` imports ``core.config`` — going through it here would
    be a circular import.
    """
    import logging

    logging.getLogger("src.core.config").warning(message, *args)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings object.

    Cached: parsing and validating on every request would be wasteful, and
    more importantly two different views of configuration inside one
    process is a bug factory.

    On a validation failure this prints the problem and exits non-zero
    rather than raising a 2,000-line pydantic traceback — the message is
    for whoever is editing ``.env``, not for a debugger.
    """
    try:
        return Settings()
    except Exception as exc:
        sys.stderr.write(
            "\n"
            "══ Configuration error ═══════════════════════════════════════\n"
            f"{exc}\n"
            "\n"
            "Fix backend/.env and try again.\n"
            "  • copy the documented template:  cp backend/.env.example backend/.env\n"
            "  • generate secrets:              make secret\n"
            "══════════════════════════════════════════════════════════════\n"
        )
        raise SystemExit(78) from exc  # EX_CONFIG
