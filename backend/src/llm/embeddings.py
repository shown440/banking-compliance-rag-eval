"""Embeddings — four providers behind one interface, with a disk cache.

Why local embeddings are the default: ``all-MiniLM-L6-v2`` is 80 MB, runs
on CPU, and costs nothing. The ablation study re-indexes the corpus once
per configuration, and an evaluation sweep does that repeatedly — which is
precisely the workload where a per-token embedding charge turns
experimentation into a budget decision. Measurement you avoid because it
costs money is measurement you do not do.

**Normalisation.** Every vector is L2-normalised on the way out. Three
consequences, all deliberate:
  * cosine similarity becomes a dot product — one multiply-add, no division;
  * pgvector's cosine and inner-product operators rank identically, so the
    distance choice cannot silently change results;
  * stored vectors are directly comparable without re-reading their norms.

**Caching.** Keyed by ``sha256(model + text)``. Re-running the harness
re-embeds only genuinely new text. The model name is part of the key
because two models produce incompatible vectors for identical text, and a
cache collision there would be invisible and catastrophic.

ক্যাশে কী-এর মধ্যে মডেলের নাম আছে — কারণ দুই মডেলের ভেক্টর একসাথে মেশালে
কোনো error হয় না, শুধু ফলাফল অর্থহীন হয়ে যায়।
"""

from __future__ import annotations

import hashlib
import json
import math
import struct
from abc import ABC, abstractmethod
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar

import numpy as np

from src.common.logging import get_logger
from src.config import Settings, get_settings
from src.exceptions import ConfigurationError

if TYPE_CHECKING:  # pragma: no cover
    pass

log = get_logger(__name__)


def l2_normalise(matrix: np.ndarray) -> np.ndarray:
    """Scale each row to unit length.

    Guards against a zero vector: an empty or whitespace-only passage can
    embed to all zeros, and dividing by that norm yields NaN, which then
    propagates silently through every similarity score it touches.
    """
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return (matrix / norms).astype(np.float32)


# ── Provider interface ────────────────────────────────────────────────


class EmbeddingProvider(ABC):
    """One method to implement, plus a declared dimension."""

    name: str = "abstract"

    @property
    @abstractmethod
    def dim(self) -> int:
        """Vector dimension. Must match ``EMBEDDING_DIM``."""

    @abstractmethod
    def embed(self, texts: list[str]) -> np.ndarray:
        """Return an ``(len(texts), dim)`` float32 array, L2-normalised."""

    @property
    def model_name(self) -> str:
        return self.name

    @property
    def costs_money(self) -> bool:
        return False


class LocalEmbeddingProvider(EmbeddingProvider):
    """sentence-transformers on CPU. Free, offline, private.

    The model is loaded lazily. Importing torch costs seconds and hundreds
    of megabytes of RSS, and a process that only reads configuration — the
    CLI printing ``--help``, a health probe — should not pay that.
    """

    name = "local"

    def __init__(
        self,
        model_name: str,
        batch_size: int = 32,
        device: str | None = None,
        threads: int | None = None,
    ) -> None:
        self._model_name = model_name
        self._batch_size = batch_size
        #: Resolved and availability-checked by
        #: Settings.resolve_torch_device(). None means "let
        #: sentence-transformers detect", which already prefers CUDA, then
        #: MPS, then CPU.
        self._device = device
        self._threads = threads
        self._model = None
        self._dim: int | None = None

    @property
    def device(self) -> str:
        """The device in use, for reporting. Loads the model if needed."""
        model = self._load()
        resolved = getattr(model, "device", None)
        return str(resolved) if resolved is not None else (self._device or "auto")

    @property
    def model_name(self) -> str:
        return self._model_name

    def _load(self):
        if self._model is not None:
            return self._model
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise ConfigurationError(
                "EMBEDDING_PROVIDER=local needs sentence-transformers, which is "
                'in the optional [local] extra:\n\n    pip install -e ".[local]"\n\n'
                "Alternatively set EMBEDDING_PROVIDER=hash for a dependency-free "
                "test embedder (no semantic meaning — never publish a metric "
                "measured with it), or use a cloud provider."
            ) from exc

        if self._threads is not None:
            # Set before the model loads: PyTorch reads the thread count
            # when it builds its intra-op pool, and changing it afterwards
            # is ignored.
            import torch

            torch.set_num_threads(self._threads)
            log.info("PyTorch intra-op threads set to %d", self._threads)

        log.info(
            "Loading embedding model: %s (device=%s)",
            self._model_name,
            self._device or "auto-detect",
        )
        self._model = SentenceTransformer(self._model_name, device=self._device)
        # sentence-transformers 5.x renamed this accessor. Both names are
        # tried so the repository works across the version range the
        # pyproject constraint allows, rather than emitting a deprecation
        # warning on every start or breaking outright on an upgrade.
        getter = getattr(
            self._model,
            "get_embedding_dimension",
            getattr(self._model, "get_sentence_embedding_dimension", None),
        )
        if getter is None:  # pragma: no cover - defensive
            raise ConfigurationError(
                "Could not determine the embedding dimension of "
                f"'{self._model_name}'. Set EMBEDDING_DIM explicitly."
            )
        self._dim = int(getter())
        log.info(
            "Embedding model ready on device: %s",
            getattr(self._model, "device", "unknown"),
        )
        log.info("Embedding model ready: %d dimensions", self._dim)
        return self._model

    @property
    def dim(self) -> int:
        if self._dim is None:
            self._load()
        return int(self._dim or 0)

    def embed(self, texts: list[str]) -> np.ndarray:
        model = self._load()
        vectors = model.encode(
            texts,
            batch_size=self._batch_size,
            normalize_embeddings=True,
            show_progress_bar=len(texts) > 256,
            convert_to_numpy=True,
        )
        return l2_normalise(np.asarray(vectors, dtype=np.float32))


class HashEmbeddingProvider(EmbeddingProvider):
    """Deterministic pseudo-embedding. **Test use only.**

    Hashes character trigrams into a fixed-width vector. This gives two
    properties the test suite needs and nothing else:

    * **Deterministic** — the same text always produces the same vector, on
      any machine, in any Python version, so a retrieval test asserting an
      ordering is stable.
    * **Free and instant** — CI exercises the fusion, reranking and metric
      code paths without downloading 2 GB of torch.

    It carries almost no semantic signal: paraphrases do not land near each
    other. A metric measured with it describes the plumbing, not the
    retrieval quality, and the harness labels any run using it accordingly.

    এটা শুধু টেস্টের জন্য। এর দিয়ে মাপা কোনো সংখ্যা প্রকাশ করা যাবে না।
    """

    name = "hash"

    def __init__(self, dim: int = 384) -> None:
        self._dim = dim

    @property
    def dim(self) -> int:
        return self._dim

    @property
    def model_name(self) -> str:
        return f"hash-{self._dim}d"

    def embed(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), self._dim), dtype=np.float32)
        for row, text in enumerate(texts):
            lowered = text.lower()
            # Character trigrams give a crude lexical overlap signal, which
            # is enough for a test to distinguish "related" from "unrelated".
            for i in range(max(len(lowered) - 2, 1)):
                trigram = lowered[i : i + 3]
                digest = hashlib.blake2b(trigram.encode(), digest_size=8).digest()
                bucket = struct.unpack("<Q", digest)[0] % self._dim
                # Signed contribution, so buckets do not merely accumulate.
                out[row, bucket] += 1.0 if bucket % 2 == 0 else -1.0
        return l2_normalise(out)


class OpenAIEmbeddingProvider(EmbeddingProvider):
    """OpenAI embeddings over plain HTTP.

    Called with ``httpx`` rather than the official SDK so the base install
    stays small and a provider outage surfaces as an HTTP status rather
    than an SDK-specific exception type the caller has to know about.
    """

    name = "openai"

    #: Declared dimensions, so a mismatch is caught before any billing.
    _DIMENSIONS: ClassVar[dict[str, int]] = {
        "text-embedding-3-small": 1536,
        "text-embedding-3-large": 3072,
        "text-embedding-ada-002": 1536,
    }

    def __init__(self, model: str, api_key: str, base_url: str, batch_size: int = 32) -> None:
        if not api_key:
            raise ConfigurationError("OPENAI_API_KEY is required for EMBEDDING_PROVIDER=openai")
        self._model = model
        self._key = api_key
        self._base = base_url.rstrip("/")
        self._batch = batch_size

    @property
    def model_name(self) -> str:
        return self._model

    @property
    def dim(self) -> int:
        return self._DIMENSIONS.get(self._model, 1536)

    @property
    def costs_money(self) -> bool:
        return True

    def embed(self, texts: list[str]) -> np.ndarray:
        import httpx

        vectors: list[list[float]] = []
        with httpx.Client(timeout=120.0) as client:
            for start in range(0, len(texts), self._batch):
                batch = texts[start : start + self._batch]
                response = client.post(
                    f"{self._base}/embeddings",
                    headers={"Authorization": f"Bearer {self._key}"},
                    json={"model": self._model, "input": batch},
                )
                response.raise_for_status()
                payload = response.json()
                # Sort by index: the API documents the order but relying on
                # response ordering for an embedding-to-text mapping is a
                # silent-corruption risk not worth taking.
                for item in sorted(payload["data"], key=lambda d: d["index"]):
                    vectors.append(item["embedding"])
        return l2_normalise(np.asarray(vectors, dtype=np.float32))


class GeminiEmbeddingProvider(EmbeddingProvider):
    """Google Gemini embeddings over plain HTTP. Free tier available."""

    name = "gemini"

    _DIMENSIONS: ClassVar[dict[str, int]] = {
        "text-embedding-004": 768,
        "embedding-001": 768,
        "gemini-embedding-001": 3072,
    }
    _ENDPOINT = "https://generativelanguage.googleapis.com/v1beta"

    def __init__(self, model: str, api_key: str, batch_size: int = 32) -> None:
        if not api_key:
            raise ConfigurationError("GEMINI_API_KEY is required for EMBEDDING_PROVIDER=gemini")
        self._model = model
        self._key = api_key
        self._batch = batch_size

    @property
    def model_name(self) -> str:
        return self._model

    @property
    def dim(self) -> int:
        return self._DIMENSIONS.get(self._model, 768)

    def embed(self, texts: list[str]) -> np.ndarray:
        import httpx

        vectors: list[list[float]] = []
        model_path = f"models/{self._model}"
        with httpx.Client(timeout=120.0) as client:
            for start in range(0, len(texts), self._batch):
                batch = texts[start : start + self._batch]
                response = client.post(
                    f"{self._ENDPOINT}/{model_path}:batchEmbedContents",
                    params={"key": self._key},
                    json={
                        "requests": [
                            {
                                "model": model_path,
                                "content": {"parts": [{"text": t}]},
                                # Asymmetric embedding: a document and a
                                # query are embedded for different purposes,
                                # and the model is told which. Passing the
                                # wrong one measurably degrades retrieval.
                                "taskType": "RETRIEVAL_DOCUMENT",
                            }
                            for t in batch
                        ]
                    },
                )
                response.raise_for_status()
                for item in response.json()["embeddings"]:
                    vectors.append(item["values"])
        return l2_normalise(np.asarray(vectors, dtype=np.float32))


# ── Cache ─────────────────────────────────────────────────────────────


class _DiskCache:
    """Append-only vector cache on disk, keyed by content hash.

    Stored as a single ``.npy`` matrix plus a JSON key index, rather than
    one file per vector: a 10,000-chunk corpus would otherwise create
    10,000 tiny files, and the filesystem overhead exceeds the embedding
    cost it was meant to avoid.

    A corrupt or unreadable cache is a warning, never an error — a cache
    is an optimisation, and an optimisation that can break the application
    is a liability.
    """

    def __init__(self, directory: Path, model_name: str, dim: int) -> None:
        self._dir = directory
        # Created eagerly: the first flush would otherwise fail on a
        # missing directory, and a cache that silently never persists
        # looks exactly like a cache that is working.
        directory.mkdir(parents=True, exist_ok=True)
        self._dim = dim
        slug = hashlib.sha256(f"{model_name}:{dim}".encode()).hexdigest()[:16]
        self._vectors_file = directory / f"{slug}.npy"
        self._index_file = directory / f"{slug}.index.json"
        self._keys: dict[str, int] = {}
        self._matrix: np.ndarray = np.zeros((0, dim), dtype=np.float32)
        self._dirty = False
        self._load()

    def _load(self) -> None:
        if not (self._vectors_file.exists() and self._index_file.exists()):
            return
        try:
            matrix = np.load(self._vectors_file)
            keys = json.loads(self._index_file.read_text())
            if matrix.shape[1] != self._dim or matrix.shape[0] != len(keys):
                log.warning("Embedding cache is inconsistent — starting fresh")
                return
            self._matrix, self._keys = matrix.astype(np.float32), keys
            log.info("Embedding cache: %d vectors", len(self._keys))
        except Exception as exc:
            log.warning("Could not read embedding cache (%s) — starting fresh", exc)

    def get(self, key: str) -> np.ndarray | None:
        position = self._keys.get(key)
        return None if position is None else self._matrix[position]

    def put_many(self, keys: list[str], vectors: np.ndarray) -> None:
        fresh = [(k, v) for k, v in zip(keys, vectors, strict=True) if k not in self._keys]
        if not fresh:
            return
        offset = self._matrix.shape[0]
        self._matrix = np.vstack(
            [self._matrix, np.asarray([v for _, v in fresh], dtype=np.float32)]
        )
        for position, (key, _) in enumerate(fresh):
            self._keys[key] = offset + position
        self._dirty = True

    def flush(self) -> None:
        if not self._dirty:
            return
        try:
            self._dir.mkdir(parents=True, exist_ok=True)
            # Write to a temporary file and rename: an interrupted write
            # would otherwise leave a truncated cache that the next run
            # discards, losing every vector in it.
            tmp_vectors = self._vectors_file.with_name(self._vectors_file.name + ".tmp")
            tmp_index = self._index_file.with_name(self._index_file.name + ".tmp")
            # Written through an open handle, NOT np.save(path): np.save
            # appends ".npy" to any path that does not already end in it,
            # so np.save("x.npy.tmp") silently writes "x.npy.tmp.npy" and
            # the rename below then fails on a file that does not exist.
            with tmp_vectors.open("wb") as handle:
                np.save(handle, self._matrix, allow_pickle=False)
            tmp_index.write_text(json.dumps(self._keys))
            # os.replace is atomic within a filesystem, so an interrupted
            # write leaves either the old cache or the new one intact,
            # never a truncated file the next run has to discard.
            tmp_vectors.replace(self._vectors_file)
            tmp_index.replace(self._index_file)
            self._dirty = False
        except Exception as exc:
            log.warning("Could not write embedding cache: %s", exc)

    def __len__(self) -> int:
        return len(self._keys)


# ── Embedder ──────────────────────────────────────────────────────────


class Embedder:
    """The embedding interface the rest of the application uses.

    Wraps a provider with caching, dimension verification and batching.
    Every other module depends on this class, never on a provider
    directly, so adding a provider is one new class and one factory line.
    """

    def __init__(
        self,
        provider: EmbeddingProvider | None = None,
        settings: Settings | None = None,
        use_cache: bool | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.provider = provider or build_provider(self.settings)
        self._use_cache = self.settings.embedding_cache_enabled if use_cache is None else use_cache
        self._cache: _DiskCache | None = None
        self._cache_hits = 0
        self._cache_misses = 0

    # ── Dimension guard ──────────────────────────────────────────────

    def verify_dimension(self) -> None:
        """Fail loudly when the provider disagrees with configuration.

        This is the guard that prevents the worst failure mode in a RAG
        system: vectors of a different width, or from a different model,
        still produce a number when compared. Nothing crashes, scores
        become noise, and the system keeps answering confidently.

        এই check না থাকলে ভুল dimension-এও কোনো error আসে না — শুধু
        similarity score অর্থহীন হয়ে যায়, আর সিস্টেম আত্মবিশ্বাসে ভুল
        উত্তর দিতে থাকে।
        """
        actual = self.provider.dim
        expected = self.settings.embedding_dim
        if actual != expected:
            raise ConfigurationError(
                f"Embedding dimension mismatch: model "
                f"'{self.provider.model_name}' produces {actual} dimensions, but "
                f"EMBEDDING_DIM is {expected}.\n"
                f"Set EMBEDDING_DIM={actual} in backend/.env, then run "
                "`make reindex` — the pgvector column width and every stored "
                "vector must change together."
            )

    @property
    def dim(self) -> int:
        return self.provider.dim

    @property
    def model_name(self) -> str:
        return self.provider.model_name

    # ── Encoding ─────────────────────────────────────────────────────

    def _cache_key(self, text: str) -> str:
        return hashlib.sha256(
            f"{self.provider.model_name}|{self.provider.dim}|{text}".encode()
        ).hexdigest()

    def _get_cache(self) -> _DiskCache:
        if self._cache is None:
            self._cache = _DiskCache(
                self.settings.embedding_cache_path, self.provider.model_name, self.provider.dim
            )
        return self._cache

    def encode(self, texts: list[str], use_cache: bool | None = None) -> np.ndarray:
        """Embed a list of texts, serving what it can from the cache.

        Only cache misses reach the provider. On the second run of an
        ablation study that is usually zero texts, which is the difference
        between a six-configuration sweep taking minutes and taking an hour.
        """
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)

        caching = self._use_cache if use_cache is None else use_cache
        if not caching:
            return self.provider.embed(texts)

        cache = self._get_cache()
        keys = [self._cache_key(t) for t in texts]
        result = np.zeros((len(texts), self.dim), dtype=np.float32)
        missing_positions: list[int] = []

        for position, key in enumerate(keys):
            cached = cache.get(key)
            if cached is None:
                missing_positions.append(position)
            else:
                result[position] = cached
                self._cache_hits += 1

        if missing_positions:
            self._cache_misses += len(missing_positions)
            fresh = self.provider.embed([texts[p] for p in missing_positions])
            for offset, position in enumerate(missing_positions):
                result[position] = fresh[offset]
            cache.put_many([keys[p] for p in missing_positions], fresh)
            cache.flush()

        return result

    def encode_one(self, text: str) -> np.ndarray:
        """Embed a single text — a query, in practice.

        Queries bypass the cache by default. Caching them would grow the
        cache without bound for no benefit, since a repeated question is
        already served by the answer cache one layer up.
        """
        return self.provider.embed([text])[0]

    # ── Statistics ───────────────────────────────────────────────────

    def cache_stats(self) -> dict[str, int | float]:
        total = self._cache_hits + self._cache_misses
        return {
            "hits": self._cache_hits,
            "misses": self._cache_misses,
            "hit_rate": round(self._cache_hits / total, 4) if total else 0.0,
            "cached_vectors": len(self._cache) if self._cache else 0,
        }

    def save_cache(self) -> None:
        if self._cache is not None:
            self._cache.flush()

    @staticmethod
    def cosine(a: np.ndarray, b: np.ndarray) -> float:
        """Cosine similarity for pre-normalised vectors.

        A plain dot product, because both arguments are unit length. The
        explicit division is kept as a fallback guard rather than assumed
        away: a vector arriving from an external store may not be
        normalised, and silently returning an out-of-range "similarity"
        would be worse than the extra arithmetic.
        """
        denominator = float(np.linalg.norm(a) * np.linalg.norm(b))
        if denominator == 0 or math.isclose(denominator, 0.0):
            return 0.0
        return float(np.dot(a, b) / denominator)


def build_provider(settings: Settings | None = None) -> EmbeddingProvider:
    """Construct the configured provider. The only place that branches."""
    s = settings or get_settings()
    kind = s.embedding_provider

    if kind == "local":
        return LocalEmbeddingProvider(
            s.embedding_model,
            s.embedding_batch_size,
            device=s.resolve_torch_device(),
            threads=s.torch_threads,
        )
    if kind == "hash":
        return HashEmbeddingProvider(s.embedding_dim)
    if kind == "openai":
        return OpenAIEmbeddingProvider(
            s.openai_embedding_model, s.openai_api_key, s.openai_base_url, s.embedding_batch_size
        )
    if kind == "gemini":
        return GeminiEmbeddingProvider(
            s.gemini_embedding_model, s.gemini_api_key, s.embedding_batch_size
        )
    raise ConfigurationError(
        f"Unknown EMBEDDING_PROVIDER '{kind}'. Valid: local, hash, openai, gemini."
    )
