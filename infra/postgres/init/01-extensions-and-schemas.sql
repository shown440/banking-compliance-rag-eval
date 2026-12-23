-- ═══════════════════════════════════════════════════════════════════
--  Runs ONCE, on first start of an empty postgres data directory.
--  Idempotent anyway, so re-running by hand is harmless.
--
--  Why this is init SQL rather than an Alembic migration: extensions and
--  schemas need privileges the application role should not hold. The
--  application connects as a role that can read and write its own tables
--  and nothing else — it cannot CREATE EXTENSION, which is correct.
--
--  এই ফাইল শুধু প্রথমবার চলে। Extension আর schema তৈরি করতে যে অধিকার
--  দরকার, সেটা application role-এর থাকা উচিত নয় — তাই এখানে আলাদা।
-- ═══════════════════════════════════════════════════════════════════

-- Dense vector storage, similarity operators and the HNSW index type.
CREATE EXTENSION IF NOT EXISTS vector;

-- Trigram matching. Used for fuzzy document-title lookup in the corpus
-- manager; the lexical retrieval path uses tsvector, not trigrams.
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- gen_random_uuid() for UUID primary keys, generated server-side.
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- ── Schemas: one per bounded context, inside one database ──────────
--  One database keeps a single transaction boundary and a single backup;
--  separate schemas keep a dump readable and let privileges be granted
--  per area later without a data migration.
CREATE SCHEMA IF NOT EXISTS rag_core;    -- documents, chunks, vectors
CREATE SCHEMA IF NOT EXISTS rag_eval;    -- golden labels, runs, ablations
CREATE SCHEMA IF NOT EXISTS rag_auth;    -- users, tokens, login attempts
CREATE SCHEMA IF NOT EXISTS rag_audit;   -- append-only hash chain

-- POSTGRES_USER from backend/.env owns the database, so it already has
-- rights on these schemas. The GRANTs are explicit so that pointing the
-- app at a managed Postgres, where the connecting role is NOT the owner,
-- fails loudly here instead of on the first INSERT.
DO $$
DECLARE
    app_role text := current_setting('clauselens.app_role', true);
BEGIN
    IF app_role IS NULL OR app_role = '' THEN
        app_role := current_user;
    END IF;
    EXECUTE format('GRANT USAGE, CREATE ON SCHEMA rag_core,  rag_eval, rag_auth, rag_audit TO %I', app_role);
END
$$;

-- Default search_path for the application role: public last, so an
-- unqualified table name can never silently resolve to a stray table in
-- public that shadows a real one.
DO $$
BEGIN
    EXECUTE format(
        'ALTER DATABASE %I SET search_path TO rag_core, rag_eval, rag_auth, rag_audit, public',
        current_database()
    );
END
$$;
