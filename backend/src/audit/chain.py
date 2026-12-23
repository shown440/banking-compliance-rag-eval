"""The audit trail's tamper-evident hash chain.

Each row's hash covers both its own canonical payload **and** the previous
row's hash::

    H(n) = SHA256( H(n-1) || canonical_json(payload_n) )

That linkage is what makes the trail tamper-*evident* rather than merely
hashed: editing one row breaks every hash after it, and — because the
verifier also checks that each row's recorded ``previous_hash`` is the
hash the chain actually produced — deleting or reordering a row is caught
too. A verifier that only recomputed each row's own hash would miss both.

চেইনের আসল শক্তি সংযোগে: একটা সারি বদলালে পরের সব hash ভেঙে যায়, আর
সারি মুছে দিলে বা জায়গা বদলালে linkage check ধরে ফেলে।

Hashes here are full-length and never truncated. A shortened chain link
would narrow the search space for a forged row.
"""

from __future__ import annotations

from typing import Any

from src.common.hashing import canonical_json, sha256_hex


def chain_hash(previous_hash: str | None, payload: dict[str, Any]) -> str:
    """One link of the append-only audit chain.

    ``H(n) = SHA256(H(n-1) || canonical_json(payload_n))``

    Each row therefore commits to the entire history before it. Editing or
    deleting any earlier row changes every later hash, which
    ``verify_chain`` detects. This is tamper-EVIDENCE, not tamper-proofing:
    someone with write access could recompute the whole chain. Making that
    impossible needs an external notary or append-only storage, and the
    README says so rather than overclaiming.

    এটা tamper-proof নয়, tamper-evident — ইতিহাস বদলালে ধরা পড়বে।
    """
    genesis = previous_hash or "0" * 64
    return sha256_hex(genesis + canonical_json(payload))


def verify_chain(rows: list[tuple[str | None, dict[str, Any], str]]) -> int | None:
    """Recompute the chain and return the index of the first broken link.

    ``rows`` is ordered oldest-first as ``(previous_hash, payload, row_hash)``.
    Returns ``None`` when the whole chain verifies.

    **Two checks, and both are necessary:**

    1. *Content* — each row's recorded hash must equal
       ``H(its stored previous_hash || its payload)``. Catches an edited
       payload.
    2. *Linkage* — each row's stored ``previous_hash`` must equal the
       **actual** preceding row's hash, and the first row's must be
       ``None``. Catches a DELETED or REORDERED row.

    Check 2 is the one that is easy to omit and fatal to leave out. With
    only the content check, every row still verifies against the
    ``previous_hash`` stored beside it, so removing a row from the middle
    of the trail leaves a sequence in which every individual row is
    internally consistent — and deletion is precisely the tampering an
    audit trail exists to detect.

    দুই নম্বর check-টা বাদ দেওয়া সহজ, কিন্তু বাদ দিলে সর্বনাশ: শুধু content
    যাচাই করলে প্রতিটা সারি তার পাশে রাখা previous_hash-এর সাথে মিলে যায়,
    তাই মাঝ থেকে একটা সারি মুছে ফেললেও সব ঠিক দেখায় — অথচ সারি মুছে ফেলাই
    সেই জিনিস, যেটা ধরার জন্য audit trail রাখা হয়।
    """
    expected_previous: str | None = None
    for index, (stored_previous, payload, recorded) in enumerate(rows):
        # Check 2: linkage to the row that actually precedes this one.
        if stored_previous != expected_previous:
            return index
        # Check 1: the recorded hash matches this row's own content.
        if chain_hash(stored_previous, payload) != recorded:
            return index
        expected_previous = recorded
    return None
