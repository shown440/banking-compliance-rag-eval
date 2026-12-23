"""Accepting a document file, safely.

An upload endpoint on a RAG system is a direct line from a stranger's
file into the text a model quotes back as regulation. Five things are
checked here, each because skipping it has a specific consequence:

1. **Extension allow-list.** Not a deny-list: a deny-list is a list of
   the formats someone already thought of.
2. **Filename sanitisation.** The name becomes a path. ``../`` in a
   filename is a write primitive, and a doc id is derived from the name,
   so the name also has to be stable.
3. **Size, measured while reading.** A ``Content-Length`` header is a
   claim by the client. The bytes are counted as they arrive and the
   read stops at the ceiling, so a lying header cannot fill the disk.
4. **Content sniffing.** A ``.pdf`` that is not a PDF, or a text file
   that is actually a binary, fails extraction later with an error that
   points at the parser rather than at the upload.
5. **No overwriting.** Writing over an existing corpus document would
   silently change what every golden label pointing at it refers to.

একটা upload endpoint মানে অচেনা ফাইল থেকে সরাসরি সেই লেখায় পৌঁছানোর পথ,
যেটা মডেল পরে regulation হিসেবে উদ্ধৃত করবে। তাই পাঁচটা ধাপেই যাচাই।

The uploaded file is written into ``CORPUS_DIR`` and nowhere else, and
the resolved destination is re-checked for containment after joining —
the same guard the ingest endpoint uses, for the same reason.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from src.common.logging import get_logger
from src.exceptions import ValidationError

log = get_logger(__name__)

#: Formats the extractor can actually read. Anything else is refused at
#: the door rather than failing inside a parser.
ALLOWED_SUFFIXES: frozenset[str] = frozenset({".md", ".txt", ".pdf"})

#: First bytes a PDF must begin with.
_PDF_MAGIC = b"%PDF-"

#: Read in chunks so a large file never sits in memory twice.
_READ_CHUNK = 64 * 1024

_UNSAFE_CHARS = re.compile(r"[^A-Za-z0-9._-]+")


@dataclass(frozen=True)
class StoredUpload:
    """Where the file landed and what it contained."""

    path: Path
    filename: str
    size_bytes: int
    suffix: str


def safe_filename(raw: str) -> str:
    """Reduce a client-supplied name to something safe to join to a path.

    Keeps the extension, strips every directory component, normalises
    Unicode (so a composed and a decomposed form of the same name do not
    become two documents with two doc ids), and replaces everything that
    is not alphanumeric, dot, dash or underscore.

    Rejects rather than silently renames when nothing usable is left: a
    file saved under a generated name is a file nobody can find again.
    """
    # PurePath handles both separators; take the last component only.
    base = raw.replace("\\", "/").rsplit("/", 1)[-1]
    base = unicodedata.normalize("NFKC", base).strip()

    stem, dot, suffix = base.rpartition(".")
    if not dot:
        raise ValidationError("The file needs an extension (.md, .txt or .pdf).")

    cleaned_stem = _UNSAFE_CHARS.sub("-", stem).strip("-.")
    cleaned_suffix = _UNSAFE_CHARS.sub("", suffix).lower()

    if not cleaned_stem:
        raise ValidationError(
            f"Could not derive a usable filename from {raw!r}. Rename the file "
            "using letters, digits, dots, dashes or underscores."
        )

    # A doc id is derived from the filename, and a 200-character name is
    # a name nobody reads. Truncating the STEM keeps the extension.
    return f"{cleaned_stem[:120]}.{cleaned_suffix}"


def _looks_like_its_extension(head: bytes, suffix: str) -> bool:
    """Is the content consistent with the declared extension?"""
    if suffix == ".pdf":
        return head.startswith(_PDF_MAGIC)

    # Text formats: a NUL byte in the first block means this is binary,
    # whatever it is named. UTF-16 text would also trip this, and that is
    # acceptable — the extractor reads UTF-8.
    if b"\x00" in head:
        return False
    try:
        head.decode("utf-8")
    except UnicodeDecodeError:
        # A multi-byte character may straddle the block boundary, so only
        # a failure early in the block is conclusive.
        try:
            head[:-4].decode("utf-8")
        except UnicodeDecodeError:
            return False
    return True


def store_upload(
    stream: BinaryIO,
    filename: str,
    *,
    corpus_dir: Path,
    max_bytes: int,
) -> StoredUpload:
    """Validate and write one uploaded document. Raises ``ValidationError``.

    The file is written only after every check passes, so a rejected
    upload leaves nothing behind to clean up.
    """
    name = safe_filename(filename)
    suffix = Path(name).suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        allowed = ", ".join(sorted(ALLOWED_SUFFIXES))
        raise ValidationError(f"Unsupported file type {suffix!r}. Allowed: {allowed}.")

    corpus_root = corpus_dir.resolve()
    destination = (corpus_root / name).resolve()
    # Re-checked AFTER joining: safe_filename removes separators, and this
    # catches anything it did not, including a symlinked corpus directory.
    if corpus_root not in destination.parents:
        raise ValidationError("Refusing to write outside the corpus directory.")

    if destination.exists():
        raise ValidationError(
            f"{name} is already in the corpus. Delete it first if you mean to "
            "replace it — overwriting would change what existing golden "
            "labels refer to without changing the labels."
        )

    # Read the whole file into memory, bounded. The ceiling is small
    # (single-digit MB) and buffering means a rejected upload never
    # creates a partial file on disk.
    blocks: list[bytes] = []
    total = 0
    while True:
        block = stream.read(_READ_CHUNK)
        if not block:
            break
        total += len(block)
        if total > max_bytes:
            raise ValidationError(
                f"File is larger than the {max_bytes // (1024 * 1024)} MB limit. "
                "The header's declared size is not trusted; the bytes are counted "
                "as they arrive."
            )
        blocks.append(block)

    if total == 0:
        raise ValidationError("The file is empty.")

    content = b"".join(blocks)
    if not _looks_like_its_extension(content[:_READ_CHUNK], suffix):
        raise ValidationError(
            f"The contents do not look like a {suffix} file. A mislabelled file "
            "fails later inside the extractor, where the error points at the "
            "parser instead of at the upload."
        )

    corpus_root.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(content)
    log.info("Stored upload %s (%d bytes) in the corpus directory", name, total)
    return StoredUpload(path=destination, filename=name, size_bytes=total, suffix=suffix)
