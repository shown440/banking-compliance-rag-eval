"""Corpus ingestion as a single transactional unit.

Documents, chunks, vectors, the ingestion record and the audit row all
commit together or not at all. That is the point of this service existing
rather than the pipeline writing to the database directly.

Why it matters concretely: a half-written index is worse than no index,
because its metrics look plausible. If chunks were committed but the
document rows were not, retrieval would return passages whose provenance
cannot be resolved — citations pointing at documents the database does not
know about. An evaluation run against that state produces numbers that
look fine and mean nothing.

অর্ধেক লেখা index কোনো index না থাকার চেয়েও খারাপ, কারণ তার metric দেখতে
স্বাভাবিক লাগে। তাই সব একসাথে commit হয়, নইলে কিছুই হয় না।
"""

from __future__ import annotations

import time
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from src.audit.service import AuditService
from src.auth.models import User
from src.common.clock import now
from src.common.logging import get_logger
from src.common.security.audit_schemas import AuditAction
from src.config import Settings, get_settings
from src.corpus.models import Chunk as ChunkRow
from src.corpus.models import Document as DocumentRow
from src.corpus.models import IngestRun
from src.llm.cache import get_answer_cache
from src.rag.constants import ChunkingStrategy
from src.rag.extraction import is_synthetic, load_corpus
from src.rag.schemas import Document, IngestStats
from src.rag.semantic.chunks import chunk_corpus
from src.rag.service import RAGPipeline

log = get_logger(__name__)


class IngestService:
    """Loads a corpus and indexes it atomically."""

    def __init__(
        self,
        session: Session,
        pipeline: RAGPipeline,
        settings: Settings | None = None,
    ) -> None:
        self.session = session
        self.pipeline = pipeline
        self.settings = settings or get_settings()
        self.audit = AuditService(session)

    def resolve_directory(self, requested: str | None) -> Path:
        """Resolve a requested directory, refusing anything outside the corpus root.

        Without this check the ingest endpoint is a filesystem read
        primitive: an authenticated analyst could point it at ``/etc`` and
        have the contents indexed and then quoted back by the answer
        endpoint. The guard is path containment after full resolution, so
        ``../../`` traversal is caught too.

        এই check না থাকলে ingest endpoint দিয়ে সার্ভারের যেকোনো ফাইল পড়ে
        index করা যেত, আর উত্তরে সেটা উদ্ধৃত হতো।
        """
        root = self.settings.corpus_path.resolve()
        if not requested:
            return root

        candidate = Path(requested).expanduser()
        if not candidate.is_absolute():
            candidate = (root / candidate).resolve()
        else:
            candidate = candidate.resolve()

        if candidate != root and root not in candidate.parents:
            raise ValueError(
                f"Refusing to ingest from '{candidate}': it is outside the "
                f"configured corpus directory ({root}). Change CORPUS_DIR if "
                "this location is genuinely intended."
            )
        return candidate

    # ── Ingestion ────────────────────────────────────────────────────

    def ingest(
        self,
        *,
        directory: str | None = None,
        reset: bool = False,
        strategy: str | ChunkingStrategy | None = None,
        actor: User | None = None,
    ) -> IngestStats:
        """Load, chunk, embed and index, in one transaction."""
        started = time.perf_counter()
        started_at = now()
        resolved = self.resolve_directory(directory)
        chosen_strategy = ChunkingStrategy(str(strategy or self.pipeline.chunking_strategy))

        documents = load_corpus(resolved)
        existing_hashes = self._existing_hashes()

        # Unchanged documents are skipped. Re-embedding identical text on
        # every ingestion wastes time and, on a cloud embedding provider,
        # money — for a result byte-identical to what is already stored.
        changed: list[Document] = []
        skipped = 0
        for document in documents:
            if existing_hashes.get(document.doc_id) == document.content_sha256 and not reset:
                skipped += 1
                log.info("Unchanged, skipping: %s", document.title)
                continue
            changed.append(document)

        if not changed and not reset:
            log.info("Nothing to do — every document is already indexed and unchanged")
            return IngestStats(
                documents_loaded=0,
                documents_skipped=skipped,
                chunks_created=0,
                chunks_embedded=0,
                strategy=chosen_strategy,
                mean_chunk_chars=0,
                embedding_model=self.pipeline.embedder.model_name,
                embedding_dim=self.pipeline.embedder.dim,
                total_chunks_in_store=self.pipeline.store.count(),
                duration_seconds=round(time.perf_counter() - started, 2),
                warnings=["All documents were already indexed and unchanged."],
            )

        self._upsert_documents(changed)

        chunks = chunk_corpus(
            changed,
            chosen_strategy,
            self.settings.chunk_size,
            self.settings.chunk_overlap,
        )
        stats = self.pipeline.ingest_chunks(chunks, reset=reset)
        stats.documents_loaded = len(changed)
        stats.documents_skipped = skipped
        stats.strategy = chosen_strategy

        if any(is_synthetic(document) for document in changed):
            stats.warnings.append(
                "Corpus contains SYNTHETIC documents, fabricated for "
                "demonstration. Answers drawn from them must not be presented "
                "as real regulatory guidance."
            )
        stats.warnings.extend(
            f"{document.metadata['warning']} ({document.metadata.get('filename')})"
            for document in changed
            if document.metadata.get("warning")
        )

        self.session.add(
            IngestRun(
                strategy=str(chosen_strategy),
                chunk_size=self.settings.chunk_size,
                chunk_overlap=self.settings.chunk_overlap,
                embedding_model=self.pipeline.embedder.model_name,
                embedding_dim=self.pipeline.embedder.dim,
                documents_loaded=len(changed),
                documents_skipped=skipped,
                chunks_created=stats.chunks_created,
                chunks_reused=stats.chunks_reused_from_cache,
                was_reset=reset,
                duration_seconds=stats.duration_seconds,
                started_at=started_at,
                finished_at=now(),
                triggered_by=actor.email if actor else "cli",
                warnings=stats.warnings,
            )
        )

        self.audit.record(
            AuditAction.CORPUS_RESET if reset else AuditAction.CORPUS_INGESTED,
            actor_id=str(actor.id) if actor else None,
            actor_email=actor.email if actor else "cli",
            actor_role=actor.role if actor else None,
            resource_type="corpus",
            # The directory NAME, not the absolute path: the path is
            # machine-specific noise in an audit row, and the name is what
            # a reader needs.
            resource_id=resolved.name,
            payload={
                "documents": len(changed),
                "chunks": stats.chunks_created,
                "strategy": str(chosen_strategy),
                "reset": reset,
                "embedding_model": self.pipeline.embedder.model_name,
            },
            summary=(
                f"Indexed {len(changed)} document(s) into {stats.chunks_created} "
                f"chunks using the '{chosen_strategy}' strategy"
            ),
        )

        # Previously cached answers were produced against different
        # evidence. Serving them now would cite passages that may no
        # longer exist.
        invalidated = get_answer_cache().invalidate_all()
        if invalidated:
            stats.warnings.append(
                f"Invalidated {invalidated} cached answer(s) — the corpus changed."
            )

        return stats

    # ── Document rows ────────────────────────────────────────────────

    def _existing_hashes(self) -> dict[str, str]:
        rows = self.session.execute(select(DocumentRow.doc_id, DocumentRow.content_sha256)).all()
        return dict(rows)

    def _upsert_documents(self, documents: list[Document]) -> None:
        if not documents:
            return
        payload = [
            {
                "doc_id": document.doc_id,
                "title": document.title,
                "source_filename": str(document.metadata.get("filename", "")),
                "source_path": document.source_path,
                "doc_format": str(document.doc_format),
                "page_count": document.page_count,
                "char_count": document.char_count,
                "content_sha256": document.content_sha256,
                "is_synthetic": is_synthetic(document),
                "doc_metadata": document.metadata,
            }
            for document in documents
        ]
        statement = pg_insert(DocumentRow).values(payload)
        statement = statement.on_conflict_do_update(
            index_elements=[DocumentRow.doc_id],
            set_={
                "title": statement.excluded.title,
                "source_filename": statement.excluded.source_filename,
                "source_path": statement.excluded.source_path,
                "page_count": statement.excluded.page_count,
                "char_count": statement.excluded.char_count,
                "content_sha256": statement.excluded.content_sha256,
                "is_synthetic": statement.excluded.is_synthetic,
                "doc_metadata": statement.excluded.doc_metadata,
            },
        )
        self.session.execute(statement)
        self.session.flush()

    # ── Deletion ─────────────────────────────────────────────────────

    def delete_document(self, doc_id: str, actor: User | None = None) -> int:
        """Delete a document and, by cascade, all of its chunks.

        The cascade is declared on the foreign key, so orphaned chunks are
        impossible — an orphan would be retrievable but uncitable, which
        is the worst of both.
        """
        document = self.session.get(DocumentRow, doc_id)
        if document is None:
            return 0

        chunk_count = (
            self.session.execute(select(ChunkRow.chunk_id).where(ChunkRow.doc_id == doc_id))
            .scalars()
            .all()
        )
        title = document.title
        self.session.delete(document)
        self.session.flush()
        self.pipeline.retriever.refresh()

        self.audit.record(
            AuditAction.DOCUMENT_DELETED,
            actor_id=str(actor.id) if actor else None,
            actor_email=actor.email if actor else "cli",
            resource_type="document",
            resource_id=doc_id,
            payload={"title": title, "chunks_removed": len(chunk_count)},
            summary=f"Deleted '{title}' and {len(chunk_count)} chunk(s)",
        )
        get_answer_cache().invalidate_all()
        return len(chunk_count)
