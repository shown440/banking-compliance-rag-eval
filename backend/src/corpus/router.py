"""Corpus endpoints: ingestion, documents, chunk browsing.

The chunk browser matters more than it looks. Writing a golden label
requires knowing the real chunk ids, and the alternative is a shell
one-liner against the database. An endpoint that lists chunks with their
section labels and a text preview is what makes hand-labelling a
reasonable task rather than a tedious one — and hand-labelling is the
activity this whole project depends on.

chunk browser ছাড়া golden label লেখা মানে DB-তে query করা। section label আর
preview সহ তালিকা থাকলে হাতে label করা সহনীয় কাজ হয় — আর এই প্রজেক্টের
সবকিছুই সেই label-এর উপর দাঁড়িয়ে।
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, Query, UploadFile, status
from sqlalchemy import func, select

from src.auth.dependencies import RequireAnalyst, RequireViewer
from src.common.dependencies import DbDep, SettingsDep
from src.common.schemas.pagination import (
    PageMeta,
)
from src.constants import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
from src.corpus.models import Chunk as ChunkRow
from src.corpus.models import Document as DocumentRow
from src.corpus.schemas import (
    ChunkSummary,
    DocumentSummary,
    IngestRequest,
    IngestResponse,
    PagedChunks,
    PagedDocuments,
    UploadResponse,
)
from src.corpus.uploads import store_upload
from src.exceptions import NotFoundError
from src.rag.dependencies import PipelineDep
from src.rag.ingestion import IngestService

router = APIRouter(prefix="/corpus", tags=["corpus"])


def _page_meta(total: int, page: int, page_size: int) -> PageMeta:
    return PageMeta(
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max((total + page_size - 1) // page_size, 1),
    )


@router.post(
    "/ingest",
    response_model=IngestResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Load, chunk, embed and index the corpus",
)
def ingest(
    payload: IngestRequest,
    db: DbDep,
    pipeline: PipelineDep,
    settings: SettingsDep,
    user: RequireAnalyst,
) -> IngestResponse:
    """Index a directory of documents in one transaction.

    Unchanged documents are skipped by content hash, so re-running this is
    cheap and safe. ``reset=true`` clears the index for the active
    chunking strategy first.

    The requested directory is checked for containment inside
    ``CORPUS_DIR``; without that check this endpoint would be a
    filesystem read primitive whose output the answer endpoint then quotes.
    """
    service = IngestService(db, pipeline, settings)
    stats = service.ingest(
        directory=payload.directory or None,
        reset=payload.reset,
        strategy=payload.strategy,
        actor=user,
    )
    # One commit for documents, chunks, vectors, the ingest record and the
    # audit row. A partially-written index produces plausible-looking
    # metrics that mean nothing.
    db.commit()
    return IngestResponse(stats=stats)


@router.post(
    "/upload",
    response_model=UploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload one document and index it",
)
def upload_document(
    db: DbDep,
    pipeline: PipelineDep,
    settings: SettingsDep,
    user: RequireAnalyst,
    file: Annotated[UploadFile, File(description="A .md, .txt or .pdf document")],
) -> UploadResponse:
    """Store one document in the corpus directory, then index it.

    Analyst and above, because this changes what every subsequent answer
    can quote. The file is validated before anything is written — type,
    name, size counted as it arrives, and content consistent with its
    extension — so a rejected upload leaves nothing on disk.

    Indexing runs in the same transaction as the document row and the
    audit entry. A file written to disk but absent from the index is the
    worst outcome here: it looks ingested and answers nothing.

    ফাইল লেখার আগেই সব যাচাই — তাই বাতিল হলে ডিস্কে কিছু পড়ে থাকে না।
    আর indexing, document row আর audit entry একই transaction-এ।
    """
    stored = store_upload(
        file.file,
        file.filename or "",
        corpus_dir=settings.corpus_path,
        max_bytes=settings.max_upload_mb * 1024 * 1024,
    )

    try:
        service = IngestService(db, pipeline, settings)
        stats = service.ingest(directory=None, reset=False, strategy=None, actor=user)
    except Exception:
        # Indexing failed, so the file must not stay in the corpus
        # directory: the next ingest would pick it up with no record of
        # where it came from, and no audit row to explain it.
        stored.path.unlink(missing_ok=True)
        raise

    db.commit()

    warning = None
    document = db.execute(
        select(DocumentRow).where(DocumentRow.source_filename == stored.filename)
    ).scalar_one_or_none()
    if document is not None and not document.is_synthetic:
        warning = (
            f"{stored.filename} carries no SYNTHETIC watermark, so the corpus is "
            "no longer entirely fabricated. The UI banner and /corpus/stats will "
            "report that, and answers may now quote material that is presented "
            "as real. Delete it if that was not intended."
        )

    return UploadResponse(
        filename=stored.filename,
        size_bytes=stored.size_bytes,
        stats=stats,
        warning=warning,
    )


@router.get(
    "/documents",
    response_model=PagedDocuments,
    summary="List indexed documents",
)
def list_documents(
    db: DbDep,
    user: RequireViewer,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
) -> PagedDocuments:
    total = int(db.execute(select(func.count()).select_from(DocumentRow)).scalar_one())

    # Chunk counts in one grouped query rather than per document — a
    # count per row is the textbook N+1, and it would be N+1 over a
    # table whose rows each hold a whole document.
    counts = dict(db.execute(select(ChunkRow.doc_id, func.count()).group_by(ChunkRow.doc_id)).all())

    rows = (
        db.execute(
            select(DocumentRow)
            .order_by(DocumentRow.title)
            .limit(page_size)
            .offset((page - 1) * page_size)
        )
        .scalars()
        .all()
    )

    return PagedDocuments(
        items=[
            DocumentSummary(
                doc_id=row.doc_id,
                title=row.title,
                source_filename=row.source_filename,
                doc_format=row.doc_format,
                page_count=row.page_count,
                chunk_count=int(counts.get(row.doc_id, 0)),
                char_count=row.char_count,
                content_sha256=row.content_sha256,
                ingested_at=row.created_at,
            )
            for row in rows
        ],
        meta=_page_meta(total, page, page_size),
    )


@router.get(
    "/chunks",
    response_model=PagedChunks,
    summary="Browse indexed chunks — use this to write golden labels",
)
def list_chunks(
    db: DbDep,
    settings: SettingsDep,
    user: RequireViewer,
    doc_id: str | None = Query(default=None, description="Restrict to one document"),
    search: str | None = Query(default=None, description="Substring match on the text"),
    strategy: str | None = Query(default=None, description="Defaults to the active strategy"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
) -> PagedChunks:
    """List chunks with their ids, section labels and a text preview.

    ``strategy`` defaults to the active one. Chunks from several
    strategies coexist in the table, and a label written against the wrong
    strategy's ids will not resolve — so the parameter is explicit rather
    than implied.
    """
    active_strategy = strategy or settings.chunking_strategy

    conditions = [ChunkRow.strategy == active_strategy]
    if doc_id:
        conditions.append(ChunkRow.doc_id == doc_id)
    if search:
        # ILIKE, not full-text search: this is a browsing aid for a human
        # writing labels, where a literal substring is what is wanted.
        conditions.append(ChunkRow.text.ilike(f"%{search}%"))

    count_query = select(func.count()).select_from(ChunkRow)
    rows_query = select(ChunkRow).order_by(ChunkRow.doc_id, ChunkRow.index)
    for condition in conditions:
        count_query = count_query.where(condition)
        rows_query = rows_query.where(condition)

    total = int(db.execute(count_query).scalar_one())
    rows = db.execute(rows_query.limit(page_size).offset((page - 1) * page_size)).scalars().all()

    preview_chars = 320
    return PagedChunks(
        items=[
            ChunkSummary(
                chunk_id=row.chunk_id,
                doc_id=row.doc_id,
                doc_title=row.doc_title,
                index=row.index,
                section=row.section,
                page=row.page,
                char_count=row.char_count,
                preview=" ".join(row.text.split())[:preview_chars],
                strategy=row.strategy,
            )
            for row in rows
        ],
        meta=_page_meta(total, page, page_size),
    )


@router.get(
    "/chunks/{chunk_id}",
    response_model=ChunkSummary,
    summary="One chunk, in full",
)
def get_chunk(chunk_id: str, db: DbDep, user: RequireViewer) -> ChunkSummary:
    """Fetch a chunk's complete text.

    Used by the UI to verify a citation without opening the source
    document — which is the whole promise of citing a section and a page.
    """
    row = db.get(ChunkRow, chunk_id)
    if row is None:
        raise NotFoundError("Chunk", chunk_id)
    return ChunkSummary(
        chunk_id=row.chunk_id,
        doc_id=row.doc_id,
        doc_title=row.doc_title,
        index=row.index,
        section=row.section,
        page=row.page,
        char_count=row.char_count,
        preview=row.text,
        strategy=row.strategy,
    )


@router.get("/stats", summary="Index composition")
def corpus_stats(db: DbDep, settings: SettingsDep, user: RequireViewer) -> dict:
    """Counts per strategy, plus synthetic-document provenance.

    The synthetic count drives the UI banner. Fabricated text must never
    be presentable as real regulation, and that guarantee is worth more
    than trusting an operator to remember.
    """
    by_strategy = dict(
        db.execute(select(ChunkRow.strategy, func.count()).group_by(ChunkRow.strategy)).all()
    )
    documents = int(db.execute(select(func.count()).select_from(DocumentRow)).scalar_one())
    synthetic = int(
        db.execute(
            select(func.count()).select_from(DocumentRow).where(DocumentRow.is_synthetic.is_(True))
        ).scalar_one()
    )
    total_chars = int(
        db.execute(select(func.coalesce(func.sum(DocumentRow.char_count), 0))).scalar_one()
    )

    return {
        "documents": documents,
        "synthetic_documents": synthetic,
        "all_documents_synthetic": documents > 0 and synthetic == documents,
        "total_characters": total_chars,
        "chunks_by_strategy": {str(k): int(v) for k, v in by_strategy.items()},
        "active_strategy": settings.chunking_strategy,
        "active_chunks": int(by_strategy.get(settings.chunking_strategy, 0)),
        "embedding_model": settings.embedding_model,
        "embedding_dim": settings.embedding_dim,
    }


@router.delete(
    "/documents/{doc_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a document and its chunks",
)
def delete_document(
    doc_id: str,
    db: DbDep,
    pipeline: PipelineDep,
    settings: SettingsDep,
    user: RequireAnalyst,
) -> None:
    """Remove a document. Chunks cascade.

    Any golden label pointing into this document stops resolving, so
    ``clauselens golden validate`` should be run afterwards — the
    validator exists precisely so this does not become an invisible
    metric regression.
    """
    service = IngestService(db, pipeline, settings)
    removed = service.delete_document(doc_id, actor=user)
    if removed == 0 and db.get(DocumentRow, doc_id) is None:
        raise NotFoundError("Document", doc_id)
    db.commit()
