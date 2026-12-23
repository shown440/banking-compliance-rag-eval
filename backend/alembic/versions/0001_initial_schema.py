"""Initial schema — corpus, vectors, golden labels, evaluation, audit.

Creates twelve tables across four schemas:

    rag_core    documents · chunks (dense vector + generated tsvector) · ingest_runs
    rag_eval    golden_questions · eval_runs · eval_question_results
                ablation_studies · ablation_entries
    rag_auth    users · refresh_tokens · login_attempts
    rag_audit   audit_events  (append-only, hash-chained)

Three details in here are the ones worth reviewing:

1. ``chunks.embedding`` is ``vector(384)``. The dimension is fixed at
   migration time from ``EMBEDDING_DIM``. Switching to an embedding model
   with a different dimension therefore needs a migration, not just a
   config edit — which is correct, because the existing vectors become
   unusable. ``make reindex`` performs that migration and re-embeds.

2. ``chunks.text_search`` is a STORED GENERATED column. Postgres maintains
   it from ``text``, so the lexical index can never drift out of sync with
   the passage it indexes — an inconsistency that is impossible to detect
   from the outside and silently degrades recall.

3. ``ix_chunks_embedding_hnsw`` is HNSW, not IVFFlat. HNSW needs no
   training pass, tolerates incremental inserts (every ingestion adds
   rows), and gives better recall at equal latency. IVFFlat would need
   rebuilding as the corpus grows.

Revision ID: 0001
Revises: None
"""

from __future__ import annotations

from collections.abc import Sequence

import pgvector.sqlalchemy
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

#: Schemas are created by infra/postgres/init on a fresh volume and by
#: alembic/env.py otherwise, so this migration can assume they exist.


def upgrade() -> None:
    op.create_table('audit_events',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('action', sa.String(length=50), nullable=False),
    sa.Column('actor_id', sa.String(length=36), nullable=True),
    sa.Column('actor_email', sa.String(length=254), nullable=True),
    sa.Column('actor_role', sa.String(length=20), nullable=True),
    sa.Column('ip_address', postgresql.INET(), nullable=True),
    sa.Column('user_agent', sa.String(length=300), nullable=True),
    sa.Column('request_id', sa.String(length=36), nullable=True),
    sa.Column('resource_type', sa.String(length=40), nullable=True),
    sa.Column('resource_id', sa.String(length=80), nullable=True),
    sa.Column('payload', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('previous_hash', sa.String(length=64), nullable=True),
    sa.Column('row_hash', sa.String(length=64), nullable=False),
    sa.Column('occurred_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('summary', sa.Text(), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_audit_events')),
    sa.UniqueConstraint('row_hash', name=op.f('uq_audit_events_row_hash')),
    schema='rag_audit'
    )
    op.create_index('ix_audit_events_action_time', 'audit_events', ['action', 'occurred_at'], unique=False, schema='rag_audit')
    op.create_index('ix_audit_events_actor', 'audit_events', ['actor_email'], unique=False, schema='rag_audit')
    op.create_index('ix_audit_events_resource', 'audit_events', ['resource_type', 'resource_id'], unique=False, schema='rag_audit')
    op.create_index(op.f('ix_rag_audit_audit_events_occurred_at'), 'audit_events', ['occurred_at'], unique=False, schema='rag_audit')
    op.create_table('login_attempts',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('email', sa.String(length=254), nullable=False),
    sa.Column('succeeded', sa.Boolean(), nullable=False),
    sa.Column('ip_address', postgresql.INET(), nullable=True),
    sa.Column('user_agent', sa.String(length=300), nullable=True),
    sa.Column('failure_reason', sa.String(length=80), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_login_attempts')),
    schema='rag_auth'
    )
    op.create_index('ix_login_attempts_email_time', 'login_attempts', ['email', 'created_at'], unique=False, schema='rag_auth')
    op.create_index('ix_login_attempts_ip_time', 'login_attempts', ['ip_address', 'created_at'], unique=False, schema='rag_auth')
    op.create_table('users',
    sa.Column('email', sa.String(length=254), nullable=False),
    sa.Column('full_name', sa.String(length=120), nullable=False),
    sa.Column('password_hash', sa.String(length=255), nullable=False),
    sa.Column('role', sa.String(length=20), nullable=False),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.Column('failed_login_count', sa.Integer(), nullable=False),
    sa.Column('locked_until', sa.DateTime(timezone=True), nullable=True),
    sa.Column('last_login_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('password_changed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("role IN ('viewer', 'analyst', 'reviewer', 'admin')", name=op.f('ck_users_role_is_known')),
    sa.CheckConstraint('char_length(email) >= 5', name=op.f('ck_users_email_plausible')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_users')),
    sa.UniqueConstraint('email', name=op.f('uq_users_email')),
    schema='rag_auth'
    )
    op.create_table('documents',
    sa.Column('doc_id', sa.String(length=12), nullable=False),
    sa.Column('title', sa.String(length=300), nullable=False),
    sa.Column('source_filename', sa.String(length=300), nullable=False),
    sa.Column('source_path', sa.Text(), nullable=False),
    sa.Column('doc_format', sa.String(length=10), nullable=False),
    sa.Column('page_count', sa.Integer(), nullable=False),
    sa.Column('char_count', sa.Integer(), nullable=False),
    sa.Column('content_sha256', sa.String(length=64), nullable=False),
    sa.Column('is_synthetic', sa.Boolean(), server_default='false', nullable=False),
    sa.Column('doc_metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('char_length(doc_id) = 12', name=op.f('ck_documents_doc_id_is_short_hash')),
    sa.CheckConstraint('page_count >= 0', name=op.f('ck_documents_page_count_non_negative')),
    sa.PrimaryKeyConstraint('doc_id', name=op.f('pk_documents')),
    schema='rag_core'
    )
    op.create_table('ingest_runs',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('strategy', sa.String(length=20), nullable=False),
    sa.Column('chunk_size', sa.Integer(), nullable=False),
    sa.Column('chunk_overlap', sa.Integer(), nullable=False),
    sa.Column('embedding_model', sa.String(length=200), nullable=False),
    sa.Column('embedding_dim', sa.Integer(), nullable=False),
    sa.Column('documents_loaded', sa.Integer(), nullable=False),
    sa.Column('documents_skipped', sa.Integer(), nullable=False),
    sa.Column('chunks_created', sa.Integer(), nullable=False),
    sa.Column('chunks_reused', sa.Integer(), nullable=False),
    sa.Column('was_reset', sa.Boolean(), nullable=False),
    sa.Column('duration_seconds', sa.Float(), nullable=False),
    sa.Column('started_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('triggered_by', sa.String(length=254), nullable=True),
    sa.Column('warnings', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_ingest_runs')),
    schema='rag_core'
    )
    op.create_index('ix_ingest_runs_started', 'ingest_runs', ['started_at'], unique=False, schema='rag_core')
    op.create_table('ablation_studies',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('study_id', sa.String(length=32), nullable=False),
    sa.Column('baseline_name', sa.String(length=80), nullable=False),
    sa.Column('best_by_mrr', sa.String(length=80), nullable=False),
    sa.Column('best_by_recall_at_5', sa.String(length=80), nullable=False),
    sa.Column('n_questions', sa.Integer(), nullable=False),
    sa.Column('corpus_documents', sa.Integer(), nullable=False),
    sa.Column('findings', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('total_duration_seconds', sa.Float(), nullable=False),
    sa.Column('estimated_usd', sa.Float(), nullable=False),
    sa.Column('run_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('triggered_by', sa.String(length=254), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_ablation_studies')),
    sa.UniqueConstraint('study_id', name=op.f('uq_ablation_studies_study_id')),
    schema='rag_eval'
    )
    op.create_table('eval_runs',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('run_id', sa.String(length=32), nullable=False),
    sa.Column('config_name', sa.String(length=80), nullable=False),
    sa.Column('mode', sa.String(length=20), nullable=False),
    sa.Column('status', sa.String(length=30), nullable=False),
    sa.Column('n_questions', sa.Integer(), nullable=False),
    sa.Column('n_answerable', sa.Integer(), nullable=False),
    sa.Column('n_unanswerable', sa.Integer(), nullable=False),
    sa.Column('recall_at_1', sa.Float(), nullable=False),
    sa.Column('recall_at_3', sa.Float(), nullable=False),
    sa.Column('recall_at_5', sa.Float(), nullable=False),
    sa.Column('recall_at_10', sa.Float(), nullable=False),
    sa.Column('precision_at_5', sa.Float(), nullable=False),
    sa.Column('mrr', sa.Float(), nullable=False),
    sa.Column('ndcg_at_5', sa.Float(), nullable=False),
    sa.Column('hit_rate', sa.Float(), nullable=False),
    sa.Column('faithfulness', sa.Float(), nullable=True),
    sa.Column('answer_coverage', sa.Float(), nullable=True),
    sa.Column('citation_accuracy', sa.Float(), nullable=True),
    sa.Column('citation_presence', sa.Float(), nullable=True),
    sa.Column('correct_abstention_rate', sa.Float(), nullable=True),
    sa.Column('over_abstention_rate', sa.Float(), nullable=True),
    sa.Column('unsupported_amount_rate', sa.Float(), nullable=True),
    sa.Column('mean_latency_ms', sa.Float(), nullable=False),
    sa.Column('p95_latency_ms', sa.Float(), nullable=False),
    sa.Column('config_fingerprint', sa.String(length=64), nullable=False),
    sa.Column('config_snapshot', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('generator_label', sa.String(length=120), nullable=True),
    sa.Column('judge_label', sa.String(length=120), nullable=True),
    sa.Column('judge_is_independent', sa.Boolean(), nullable=False),
    sa.Column('corpus_chunks', sa.Integer(), nullable=False),
    sa.Column('golden_revision_max', sa.Integer(), nullable=False),
    sa.Column('llm_calls', sa.Integer(), nullable=False),
    sa.Column('estimated_usd', sa.Float(), nullable=False),
    sa.Column('metrics_detail', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('warnings', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('duration_seconds', sa.Float(), nullable=False),
    sa.Column('run_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('triggered_by', sa.String(length=254), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('n_questions >= 0', name=op.f('ck_eval_runs_n_questions_non_negative')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_eval_runs')),
    sa.UniqueConstraint('run_id', name=op.f('uq_eval_runs_run_id')),
    schema='rag_eval'
    )
    op.create_index('ix_eval_runs_config_name', 'eval_runs', ['config_name'], unique=False, schema='rag_eval')
    op.create_index('ix_eval_runs_fingerprint_time', 'eval_runs', ['config_fingerprint', 'run_at'], unique=False, schema='rag_eval')
    op.create_table('golden_questions',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('qid', sa.String(length=40), nullable=False),
    sa.Column('question', sa.Text(), nullable=False),
    sa.Column('relevant_chunk_ids', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('relevant_doc_ids', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('expected_answer_points', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('is_answerable', sa.Boolean(), nullable=False),
    sa.Column('category', sa.String(length=40), nullable=False),
    sa.Column('difficulty', sa.String(length=10), nullable=False),
    sa.Column('notes', sa.Text(), nullable=False),
    sa.Column('labelled_by', sa.String(length=254), nullable=True),
    sa.Column('revision', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("difficulty IN ('easy', 'medium', 'hard')", name=op.f('ck_golden_questions_difficulty_is_known')),
    sa.CheckConstraint('(is_answerable = false) OR (jsonb_array_length(relevant_chunk_ids) > 0) OR (jsonb_array_length(relevant_doc_ids) > 0)', name=op.f('ck_golden_questions_answerable_needs_labels')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_golden_questions')),
    sa.UniqueConstraint('qid', name='qid_unique'),
    schema='rag_eval'
    )
    op.create_index('ix_golden_questions_answerable', 'golden_questions', ['is_answerable'], unique=False, schema='rag_eval')
    op.create_index('ix_golden_questions_category', 'golden_questions', ['category'], unique=False, schema='rag_eval')
    op.create_table('refresh_tokens',
    sa.Column('user_id', sa.UUID(), nullable=False),
    sa.Column('jti', sa.String(length=64), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('used_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('replaced_by_jti', sa.String(length=64), nullable=True),
    sa.Column('user_agent', sa.String(length=300), nullable=True),
    sa.Column('ip_address', postgresql.INET(), nullable=True),
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['rag_auth.users.id'], name=op.f('fk_refresh_tokens_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_refresh_tokens')),
    sa.UniqueConstraint('jti', name=op.f('uq_refresh_tokens_jti')),
    schema='rag_auth'
    )
    op.create_index('ix_refresh_tokens_user_active', 'refresh_tokens', ['user_id', 'revoked_at'], unique=False, schema='rag_auth')
    op.create_table('chunks',
    sa.Column('chunk_id', sa.String(length=64), nullable=False),
    sa.Column('doc_id', sa.String(length=12), nullable=False),
    sa.Column('doc_title', sa.String(length=300), nullable=False),
    sa.Column('text', sa.Text(), nullable=False),
    sa.Column('index', sa.Integer(), nullable=False),
    sa.Column('page', sa.Integer(), nullable=True),
    sa.Column('section', sa.String(length=60), nullable=True),
    sa.Column('section_heading', sa.String(length=300), nullable=True),
    sa.Column('char_start', sa.Integer(), nullable=False),
    sa.Column('char_end', sa.Integer(), nullable=False),
    sa.Column('char_count', sa.Integer(), nullable=False),
    sa.Column('strategy', sa.String(length=20), nullable=False),
    sa.Column('content_sha256', sa.String(length=64), nullable=False),
    sa.Column('embedding', pgvector.sqlalchemy.vector.VECTOR(dim=384), nullable=True),
    sa.Column('embedding_model', sa.String(length=200), nullable=True),
    sa.Column('embedding_dim', sa.Integer(), nullable=True),
    sa.Column('text_search', postgresql.TSVECTOR(), sa.Computed("to_tsvector('english', text)", persisted=True), nullable=True),
    sa.Column('chunk_metadata', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("strategy IN ('fixed', 'recursive', 'section')", name=op.f('ck_chunks_strategy_is_known')),
    sa.CheckConstraint('index >= 0', name=op.f('ck_chunks_index_non_negative')),
    sa.ForeignKeyConstraint(['doc_id'], ['rag_core.documents.doc_id'], name=op.f('fk_chunks_doc_id_documents'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('chunk_id', name=op.f('pk_chunks')),
    sa.UniqueConstraint('doc_id', 'strategy', 'index', name='chunk_position_unique'),
    schema='rag_core'
    )
    op.create_index('ix_chunks_content_hash', 'chunks', ['content_sha256'], unique=False, schema='rag_core')
    op.create_index('ix_chunks_doc_strategy', 'chunks', ['doc_id', 'strategy'], unique=False, schema='rag_core')
    op.create_index('ix_chunks_embedding_hnsw', 'chunks', ['embedding'], unique=False, schema='rag_core', postgresql_using='hnsw', postgresql_with={'m': 16, 'ef_construction': 64}, postgresql_ops={'embedding': 'vector_cosine_ops'})
    op.create_index('ix_chunks_text_search', 'chunks', ['text_search'], unique=False, schema='rag_core', postgresql_using='gin')
    op.create_table('ablation_entries',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('study_id', sa.BigInteger(), nullable=False),
    sa.Column('config_name', sa.String(length=80), nullable=False),
    sa.Column('config_snapshot', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('is_baseline', sa.Boolean(), nullable=False),
    sa.Column('recall_at_1', sa.Float(), nullable=False),
    sa.Column('recall_at_3', sa.Float(), nullable=False),
    sa.Column('recall_at_5', sa.Float(), nullable=False),
    sa.Column('recall_at_10', sa.Float(), nullable=False),
    sa.Column('mrr', sa.Float(), nullable=False),
    sa.Column('ndcg_at_5', sa.Float(), nullable=False),
    sa.Column('precision_at_5', sa.Float(), nullable=False),
    sa.Column('mean_latency_ms', sa.Float(), nullable=False),
    sa.Column('chunks_indexed', sa.Integer(), nullable=False),
    sa.Column('index_build_seconds', sa.Float(), nullable=False),
    sa.Column('document_level_scoring', sa.Boolean(), nullable=False),
    sa.Column('deltas', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('significance', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('intervals', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.ForeignKeyConstraint(['study_id'], ['rag_eval.ablation_studies.id'], name=op.f('fk_ablation_entries_study_id_ablation_studies'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_ablation_entries')),
    schema='rag_eval'
    )
    op.create_index('ix_ablation_entries_study', 'ablation_entries', ['study_id'], unique=False, schema='rag_eval')
    op.create_table('eval_question_results',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('run_id', sa.BigInteger(), nullable=False),
    sa.Column('qid', sa.String(length=40), nullable=False),
    sa.Column('question', sa.Text(), nullable=False),
    sa.Column('category', sa.String(length=40), nullable=False),
    sa.Column('is_answerable', sa.Boolean(), nullable=False),
    sa.Column('retrieved_chunk_ids', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('relevant_chunk_ids', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('cited_chunk_ids', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('recall_at_5', sa.Float(), nullable=False),
    sa.Column('reciprocal_rank', sa.Float(), nullable=False),
    sa.Column('ndcg_at_5', sa.Float(), nullable=False),
    sa.Column('first_relevant_rank', sa.Integer(), nullable=True),
    sa.Column('answer_text', sa.Text(), nullable=False),
    sa.Column('abstained', sa.Boolean(), nullable=False),
    sa.Column('faithfulness', sa.Float(), nullable=True),
    sa.Column('coverage', sa.Float(), nullable=True),
    sa.Column('citation_accuracy_score', sa.Float(), nullable=True),
    sa.Column('latency_ms', sa.Float(), nullable=False),
    sa.Column('diagnosis', sa.String(length=200), nullable=False),
    sa.ForeignKeyConstraint(['run_id'], ['rag_eval.eval_runs.id'], name=op.f('fk_eval_question_results_run_id_eval_runs'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_eval_question_results')),
    schema='rag_eval'
    )
    op.create_index('ix_eval_question_results_qid', 'eval_question_results', ['qid'], unique=False, schema='rag_eval')
    op.create_index('ix_eval_question_results_run', 'eval_question_results', ['run_id'], unique=False, schema='rag_eval')


def downgrade() -> None:
    op.drop_index('ix_eval_question_results_run', table_name='eval_question_results', schema='rag_eval')
    op.drop_index('ix_eval_question_results_qid', table_name='eval_question_results', schema='rag_eval')
    op.drop_table('eval_question_results', schema='rag_eval')
    op.drop_index('ix_ablation_entries_study', table_name='ablation_entries', schema='rag_eval')
    op.drop_table('ablation_entries', schema='rag_eval')
    op.drop_index('ix_chunks_text_search', table_name='chunks', schema='rag_core', postgresql_using='gin')
    op.drop_index('ix_chunks_embedding_hnsw', table_name='chunks', schema='rag_core', postgresql_using='hnsw', postgresql_with={'m': 16, 'ef_construction': 64}, postgresql_ops={'embedding': 'vector_cosine_ops'})
    op.drop_index('ix_chunks_doc_strategy', table_name='chunks', schema='rag_core')
    op.drop_index('ix_chunks_content_hash', table_name='chunks', schema='rag_core')
    op.drop_table('chunks', schema='rag_core')
    op.drop_index('ix_refresh_tokens_user_active', table_name='refresh_tokens', schema='rag_auth')
    op.drop_table('refresh_tokens', schema='rag_auth')
    op.drop_index('ix_golden_questions_category', table_name='golden_questions', schema='rag_eval')
    op.drop_index('ix_golden_questions_answerable', table_name='golden_questions', schema='rag_eval')
    op.drop_table('golden_questions', schema='rag_eval')
    op.drop_index('ix_eval_runs_fingerprint_time', table_name='eval_runs', schema='rag_eval')
    op.drop_index('ix_eval_runs_config_name', table_name='eval_runs', schema='rag_eval')
    op.drop_table('eval_runs', schema='rag_eval')
    op.drop_table('ablation_studies', schema='rag_eval')
    op.drop_index('ix_ingest_runs_started', table_name='ingest_runs', schema='rag_core')
    op.drop_table('ingest_runs', schema='rag_core')
    op.drop_table('documents', schema='rag_core')
    op.drop_table('users', schema='rag_auth')
    op.drop_index('ix_login_attempts_ip_time', table_name='login_attempts', schema='rag_auth')
    op.drop_index('ix_login_attempts_email_time', table_name='login_attempts', schema='rag_auth')
    op.drop_table('login_attempts', schema='rag_auth')
    op.drop_index(op.f('ix_rag_audit_audit_events_occurred_at'), table_name='audit_events', schema='rag_audit')
    op.drop_index('ix_audit_events_resource', table_name='audit_events', schema='rag_audit')
    op.drop_index('ix_audit_events_actor', table_name='audit_events', schema='rag_audit')
    op.drop_index('ix_audit_events_action_time', table_name='audit_events', schema='rag_audit')
    op.drop_table('audit_events', schema='rag_audit')
