"""ChromaDB store — kept wired so the vector-database swap is demonstrable.

This adapter exists for one reason that is worth being honest about: the
claim "the vector store is pluggable" is cheap to make and usually
untrue. A second, fully implemented and tested backend is the proof.

It is not the default. Chroma persists to a directory on local disk, which
means an API replica cannot share the index, there is no transaction
spanning the document metadata and the vectors, and the index is not part
of the database backup. For a multi-user financial application those are
disqualifying — the reasoning is in
``docs/adr/0001-postgres-pgvector-as-system-of-record.md``.

Chroma is, however, genuinely better at one thing: ``pip install`` and go,
no server. For someone cloning the repository to read it, ``VECTOR_STORE=
chroma`` runs the whole pipeline with no database at all.

এটা default নয়, কিন্তু সম্পূর্ণ কার্যকর — "vector store পরিবর্তনযোগ্য" কথাটা
প্রমাণ করার জন্যই এটা আছে। আর DB ছাড়া কেউ শুধু কোড পড়তে চাইলে এটা দিয়েই চলে।
"""

from __future__ import annotations

from typing import Any

import numpy as np

from src.common.logging import get_logger
from src.config import get_settings
from src.exceptions import ConfigurationError
from src.providers.vector_store.base import ScoredChunk
from src.rag.constants import ChunkingStrategy
from src.rag.schemas import Chunk

log = get_logger(__name__)

#: Chroma metadata values must be scalars, so nested dicts cannot be
#: stored. Everything needed to rebuild a Chunk is flattened into these
#: keys, and nothing else is kept.
_METADATA_KEYS = (
    "doc_id",
    "doc_title",
    "index",
    "page",
    "section",
    "section_heading",
    "char_start",
    "char_end",
    "strategy",
    "content_sha256",
)


class ChromaStore:
    """Persistent local vector store, no server process."""

    def __init__(self, path: str | None = None, collection: str | None = None) -> None:
        try:
            import chromadb
        except ImportError as exc:
            raise ConfigurationError(
                "VECTOR_STORE=chroma needs the optional [chroma] extra:\n\n"
                '    pip install -e ".[chroma]"\n\n'
                "Or use VECTOR_STORE=pgvector (the default) / memory."
            ) from exc

        settings = get_settings()
        self._path = str(path or settings.chroma_dir)
        self._collection_name = collection or settings.collection_name
        self._client = chromadb.PersistentClient(path=self._path)
        self._collection = self._client.get_or_create_collection(
            name=self._collection_name,
            # Cosine, to match every other store in this project. Chroma's
            # default is L2; leaving it would make the same corpus rank
            # differently depending on the backend, which would corrupt
            # any comparison between them.
            metadata={"hnsw:space": "cosine"},
        )
        log.info("Chroma store at %s, collection '%s'", self._path, self._collection_name)

    @property
    def kind(self) -> str:
        return "chroma"

    # ── Mapping ──────────────────────────────────────────────────────

    @staticmethod
    def _to_metadata(chunk: Chunk) -> dict[str, Any]:
        """Flatten a chunk to scalar metadata.

        ``None`` is not storable, so a missing page becomes ``-1`` and a
        missing section becomes ``""``. Both are mapped back on read; the
        sentinels never escape this class.
        """
        return {
            "doc_id": chunk.doc_id,
            "doc_title": chunk.doc_title,
            "index": chunk.index,
            "page": chunk.page if chunk.page is not None else -1,
            "section": chunk.section or "",
            "section_heading": chunk.section_heading or "",
            "char_start": chunk.char_start,
            "char_end": chunk.char_end,
            "strategy": str(chunk.strategy),
            "content_sha256": chunk.content_sha256,
        }

    @staticmethod
    def _to_chunk(chunk_id: str, document: str, metadata: dict[str, Any]) -> Chunk:
        raw_page = metadata.get("page", -1)
        return Chunk(
            chunk_id=chunk_id,
            doc_id=str(metadata.get("doc_id", "")),
            doc_title=str(metadata.get("doc_title", "")),
            text=document,
            index=int(metadata.get("index", 0)),
            page=None if raw_page in (-1, None) else int(raw_page),
            section=str(metadata.get("section") or "") or None,
            section_heading=str(metadata.get("section_heading") or "") or None,
            char_start=int(metadata.get("char_start", 0)),
            char_end=int(metadata.get("char_end", 0)),
            strategy=ChunkingStrategy(str(metadata.get("strategy", "section"))),
            content_sha256=str(metadata.get("content_sha256", "")),
            metadata={"strategy": str(metadata.get("strategy", "section"))},
        )

    # ── Writing ──────────────────────────────────────────────────────

    def add(self, chunks: list[Chunk], vectors: np.ndarray) -> int:
        if not chunks:
            return 0
        if len(chunks) != vectors.shape[0]:
            raise ValueError(f"Mismatch: {len(chunks)} chunks, {vectors.shape[0]} vectors")

        # `upsert` rather than `add`: `add` raises on a duplicate id, which
        # would make re-ingesting an unchanged corpus an error instead of a
        # no-op. Idempotent ingestion is the contract every store honours here.
        self._collection.upsert(
            ids=[c.chunk_id for c in chunks],
            embeddings=[v.tolist() for v in vectors],
            documents=[c.text for c in chunks],
            metadatas=[self._to_metadata(c) for c in chunks],
        )
        return len(chunks)

    # ── Dense retrieval ──────────────────────────────────────────────

    def search_dense(self, query_vector: np.ndarray, k: int) -> list[ScoredChunk]:
        total = self.count()
        if total == 0:
            return []

        result = self._collection.query(
            query_embeddings=[query_vector.tolist()],
            n_results=min(k, total),
            include=["documents", "metadatas", "distances"],
        )
        # Chroma types every field of a query result as optional, and a
        # miss really does come back as None rather than an empty list.
        # Indexing into that is a crash in the retrieval path, so each
        # field collapses to an empty list first.
        #
        # Chroma-র প্রতিটা field optional — নেই মানে None, খালি list নয়।
        # তাই সরাসরি index করলে retrieval path-এ crash হবে।
        ids = (result.get("ids") or [[]])[0]
        documents = (result.get("documents") or [[]])[0]
        metadatas = (result.get("metadatas") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]

        out: list[ScoredChunk] = []
        for chunk_id, document, metadata, distance in zip(
            ids, documents, metadatas, distances, strict=True
        ):
            # Chroma returns cosine DISTANCE; every store in this project
            # returns similarity, higher-is-better.
            out.append((self._to_chunk(chunk_id, document, dict(metadata)), 1.0 - float(distance)))
        return out

    # ── Reading ──────────────────────────────────────────────────────

    def get(self, chunk_id: str) -> Chunk | None:
        result = self._collection.get(ids=[chunk_id], include=["documents", "metadatas"])
        found = result.get("ids") or []
        documents = result.get("documents") or []
        metadatas = result.get("metadatas") or []
        if not found or not documents or not metadatas:
            return None
        return self._to_chunk(found[0], documents[0], dict(metadatas[0]))

    def all_chunks(self) -> list[Chunk]:
        result = self._collection.get(include=["documents", "metadatas"])
        return [
            self._to_chunk(chunk_id, document, dict(metadata))
            for chunk_id, document, metadata in zip(
                result.get("ids") or [],
                result.get("documents") or [],
                result.get("metadatas") or [],
                strict=True,
            )
        ]

    def all_chunk_ids(self) -> set[str]:
        return set(self._collection.get(include=[]).get("ids") or [])

    def count(self) -> int:
        return int(self._collection.count())

    def document_count(self) -> int:
        return len({c.doc_id for c in self.all_chunks()})

    def reset(self) -> None:
        self._client.delete_collection(self._collection_name)
        self._collection = self._client.get_or_create_collection(
            name=self._collection_name, metadata={"hnsw:space": "cosine"}
        )
        log.info("Chroma collection '%s' reset", self._collection_name)
