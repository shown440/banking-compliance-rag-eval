"""Corpus API contracts: ingestion requests and document/chunk listings.

``ChunkSummary.chunk_id`` is strategy-specific by construction — the
strategy letter is part of the id. That is deliberate and is the trap this
project documents loudly: a golden label written against ``section``
chunks cannot resolve against a ``fixed`` index, and silently scoring it
as a miss would make a configuration change look like a quality
regression.

chunk id-তে strategy-এর অক্ষর থাকে — ইচ্ছাকৃত। এক strategy-র label অন্য
strategy-র index-এ মিলবে না, আর সেটা চুপচাপ "miss" ধরলে ভুল সিদ্ধান্ত হবে।
"""

from __future__ import annotations

from datetime import datetime

from src.common.schemas.base import _Request, _Response
from src.common.schemas.pagination import PageMeta
from src.rag.constants import ChunkingStrategy
from src.rag.schemas import IngestStats


class IngestRequest(_Request):
    #: Blank means the configured CORPUS_DIR. An arbitrary path is rejected
    #: by the service layer unless it resolves inside the configured
    #: directory — otherwise this endpoint is a filesystem read primitive.
    directory: str = ""
    reset: bool = False
    strategy: ChunkingStrategy | None = None


class IngestResponse(_Response):
    stats: IngestStats


class UploadResponse(_Response):
    """What was stored, and what indexing it produced."""

    filename: str
    size_bytes: int
    stats: IngestStats
    #: Present when the uploaded document carries no SYNTHETIC watermark.
    #: The corpus ships entirely fabricated and the UI says so; one real
    #: document silently invalidates that banner for every answer, so the
    #: upload says it out loud instead.
    #:
    #: আপলোড করা ফাইলে SYNTHETIC জলছাপ না থাকলে পুরো করপাসের "সবই
    #: কাল্পনিক" দাবিটা আর সত্যি থাকে না — তাই সেটা স্পষ্ট করে বলা হয়।
    warning: str | None = None


class DocumentSummary(_Response):
    doc_id: str
    title: str
    source_filename: str
    doc_format: str
    page_count: int
    chunk_count: int
    char_count: int
    content_sha256: str
    ingested_at: datetime


class ChunkSummary(_Response):
    chunk_id: str
    doc_id: str
    doc_title: str
    index: int
    section: str | None = None
    page: int | None = None
    char_count: int
    preview: str
    strategy: str


class PagedDocuments(_Response):
    items: list[DocumentSummary]
    meta: PageMeta


class PagedChunks(_Response):
    items: list[ChunkSummary]
    meta: PageMeta
