"""Content hashing and cache keys — deterministic, never security.

Three jobs, all of them about *identity* rather than secrecy: recognising
a document that has already been ingested, labelling a chunk stably, and
building a cache key that changes when any input to the cached computation
changes.

The audit trail's tamper-evident chain is a different responsibility and
lives in :mod:`src.audit.chain`, because a cache key may be truncated for
readability while a chain link may never be.

এখানকার hash গোপনীয়তার জন্য নয়, পরিচয়ের জন্য — একই লেখা মানেই একই hash।
Audit chain আলাদা মডিউলে, কারণ সেখানে hash ছোট করা যায় না।
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

_ENCODING = "utf-8"


def sha256_hex(data: str | bytes) -> str:
    if isinstance(data, str):
        data = data.encode(_ENCODING)
    return hashlib.sha256(data).hexdigest()


def content_hash(text: str) -> str:
    """Identity of a document or chunk body.

    Whitespace is normalised first so that a PDF re-extracted with a
    different line-wrapping is recognised as the same content. Without
    this, a harmless re-extraction looks like a brand-new document and
    every golden label pointing into it silently stops resolving.
    """
    normalised = " ".join(text.split())
    return sha256_hex(normalised)


def short_hash(text: str, length: int = 12) -> str:
    """Truncated hash for human-facing identifiers.

    12 hex characters = 48 bits. At a few hundred thousand documents the
    collision probability is negligible, and a readable id matters because
    these appear in golden labels that a person maintains by hand.
    """
    if not 4 <= length <= 64:
        raise ValueError("length must be between 4 and 64 hex characters")
    return sha256_hex(text)[:length]


def canonical_json(value: Any) -> str:
    """JSON with sorted keys and no insignificant whitespace.

    Canonicalisation is what makes the hash reproducible across Python
    versions and dict insertion orders.
    """
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


def cache_key(*parts: Any) -> str:
    """Stable key over any mix of scalars, dicts and lists.

    Used for the answer cache, where the key is
    ``(question, retrieval fingerprint, generator label)``. Including the
    fingerprint is the important part: change any retrieval setting and
    every cached answer is automatically unreachable, so the system can
    never serve an answer produced by a configuration you have edited.
    """
    return sha256_hex("|".join(canonical_json(p) for p in parts))
