"""In-memory vector store.

Used by the ablation harness and the test suite. Cosine similarity over a
single contiguous matrix, which for the corpus sizes this project targets
is faster than any index: a brute-force scan of 100,000 × 384 float32 is
roughly 150 MB of sequential reads, and NumPy does it in milliseconds,
with no approximation and therefore perfect recall.

That last point matters for the ablation specifically. An approximate
index (HNSW included) can miss a true nearest neighbour, so a measured
difference between two configurations could come from the index rather
than from the change being tested. Exact search removes that confound.

Ablation-এ exact search ব্যবহার করা হয়, কারণ approximate index নিজেই কিছু
ফলাফল মিস করতে পারে — তখন দুই config-এর পার্থক্য index-এর কারণেও হতে পারে,
যেটা পরীক্ষার উদ্দেশ্যই নষ্ট করে।
"""

from __future__ import annotations

import numpy as np

from src.common.logging import get_logger
from src.providers.vector_store.base import ScoredChunk
from src.rag.schemas import Chunk

log = get_logger(__name__)


class InMemoryStore:
    """Exact nearest-neighbour search over a NumPy matrix."""

    def __init__(self) -> None:
        self._chunks: list[Chunk] = []
        self._matrix: np.ndarray | None = None
        self._by_id: dict[str, int] = {}

    @property
    def kind(self) -> str:
        return "memory"

    def add(self, chunks: list[Chunk], vectors: np.ndarray) -> int:
        if not chunks:
            return 0
        if len(chunks) != vectors.shape[0]:
            raise ValueError(
                f"Chunk/vector count mismatch: {len(chunks)} chunks, "
                f"{vectors.shape[0]} vectors — a misalignment here would "
                "attach every vector to the wrong passage."
            )

        fresh_chunks: list[Chunk] = []
        fresh_rows: list[np.ndarray] = []
        for chunk, vector in zip(chunks, vectors, strict=True):
            if chunk.chunk_id in self._by_id:
                # Idempotent on chunk_id: overwrite in place rather than
                # appending a second copy.
                self._matrix[self._by_id[chunk.chunk_id]] = vector  # type: ignore[index]
                self._chunks[self._by_id[chunk.chunk_id]] = chunk
                continue
            self._by_id[chunk.chunk_id] = len(self._chunks) + len(fresh_chunks)
            fresh_chunks.append(chunk)
            fresh_rows.append(vector)

        if fresh_chunks:
            block = np.asarray(fresh_rows, dtype=np.float32)
            self._matrix = block if self._matrix is None else np.vstack([self._matrix, block])
            self._chunks.extend(fresh_chunks)

        return len(fresh_chunks)

    def search_dense(self, query_vector: np.ndarray, k: int) -> list[ScoredChunk]:
        if self._matrix is None or not self._chunks:
            return []

        # Vectors are L2-normalised on the way in, so a dot product IS the
        # cosine similarity — no division, no per-row norms.
        similarities = self._matrix @ np.asarray(query_vector, dtype=np.float32)
        k = min(k, len(self._chunks))

        # argpartition is O(n) and finds the top k unordered; sorting only
        # those k is O(k log k). Sorting all n would be wasteful when k is
        # 20 and n is 100,000.
        top = np.argpartition(-similarities, k - 1)[:k]
        top = top[np.argsort(-similarities[top])]
        return [(self._chunks[i], float(similarities[i])) for i in top]

    def get(self, chunk_id: str) -> Chunk | None:
        position = self._by_id.get(chunk_id)
        return None if position is None else self._chunks[position]

    def all_chunks(self) -> list[Chunk]:
        return list(self._chunks)

    def all_chunk_ids(self) -> set[str]:
        return set(self._by_id)

    def count(self) -> int:
        return len(self._chunks)

    def document_count(self) -> int:
        return len({c.doc_id for c in self._chunks})

    def reset(self) -> None:
        self._chunks = []
        self._matrix = None
        self._by_id = {}
