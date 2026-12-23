"""Document loading, with page-level provenance preserved.

Why page numbers are worth this much trouble: a compliance answer citing
"BFIU Guidelines" is unusable, because nobody can check it. One citing
"BFIU Guidelines §4.2, p.17" can be verified by a person in ten seconds.
That difference is the entire gap between a demo and a tool a compliance
officer would actually open.

The mechanism: page boundaries are injected into the extracted text as a
sentinel string, ``[[PAGE:n]]``. A sentinel inside the text survives
arbitrary splitting by any chunker; metadata attached to a page object
does not, because chunking operates on one continuous text stream. The
sentinel is stripped when the chunk's final body is built.

পেজ নম্বর টেক্সটের ভেতরে sentinel হিসেবে রাখা হয়, কারণ chunking একটানা
টেক্সটের উপর কাজ করে — আলাদা metadata সেখানে টিকে থাকে না।
"""

from __future__ import annotations

from pathlib import Path

from src.common.hashing import content_hash, short_hash
from src.common.logging import get_logger
from src.config import get_settings
from src.constants import PAGE_MARKER_TEMPLATE
from src.exceptions import CorpusError
from src.rag.constants import DocumentFormat
from src.rag.schemas import Document

log = get_logger(__name__)

#: Markers that a loaded file is part of the fabricated sample corpus.
#: Checked so the API, the UI banner and exported reports can state it,
#: rather than relying on a human to remember.
_SYNTHETIC_MARKERS = ("SYNTHETIC", "FABRICATED", "synthetic-")

#: Filenames that live in the corpus directory but are not corpus.
_NON_CORPUS_STEMS = frozenset({"readme", "license", "licence", "notice", "changelog"})


def document_id(filename: str) -> str:
    """Stable 12-hex-char id derived from the filename.

    Derived from the NAME, not the content, on purpose. Re-ingesting a
    corrected version of the same document must keep the same ``doc_id``,
    otherwise every golden label referencing it breaks on a typo fix.
    Content changes are tracked separately by ``content_sha256``.

    নাম থেকে id তৈরি, বিষয়বস্তু থেকে নয় — তাই ডকুমেন্ট সংশোধন করলেও
    golden label কাজ করতে থাকে।
    """
    return short_hash(filename, 12)


def _title_from_filename(path: Path) -> str:
    """``bfiu-aml-guidelines.pdf`` → ``Bfiu Aml Guidelines``.

    Crude but predictable. A wrong-looking title is visible immediately in
    the UI and is fixed by renaming the file, which is a better failure
    mode than parsing a title out of the document body and getting a page
    header or a confidentiality notice instead.
    """
    return path.stem.replace("-", " ").replace("_", " ").strip().title()


def load_pdf(path: Path) -> Document:
    """Extract text from a PDF, page by page, with page markers."""
    try:
        from pypdf import PdfReader
    except ImportError as exc:  # pragma: no cover - pypdf is a base dependency
        raise CorpusError("pypdf is required to read PDF files.") from exc

    reader = PdfReader(str(path))
    parts: list[str] = []
    empty_pages = 0

    for number, page in enumerate(reader.pages, start=1):
        try:
            text = (page.extract_text() or "").strip()
        except Exception as exc:
            log.warning("Page %d of %s failed to extract: %s", number, path.name, exc)
            text = ""
        if text:
            parts.append(f"{PAGE_MARKER_TEMPLATE.format(page=number)}\n{text}")
        else:
            empty_pages += 1

    body = "\n\n".join(parts)
    metadata: dict[str, object] = {"filename": path.name, "empty_pages": empty_pages}
    if empty_pages and empty_pages == len(reader.pages):
        # Almost always a scanned PDF: images of text, no text layer.
        # Saying so is far more useful than "no documents found".
        metadata["warning"] = (
            "No extractable text on any page — this is probably a scanned "
            "PDF. It needs OCR before it can be indexed."
        )

    return Document(
        doc_id=document_id(path.name),
        source_path=str(path),
        title=_title_from_filename(path),
        text=body,
        doc_format=DocumentFormat.PDF,
        page_count=len(reader.pages),
        content_sha256=content_hash(body),
        metadata=metadata,
    )


def load_text(path: Path) -> Document:
    """Load a ``.txt`` or ``.md`` file.

    ``errors="replace"`` rather than failing: a single bad byte in a
    40-page document should not make the whole corpus unindexable.
    """
    body = path.read_text(encoding="utf-8", errors="replace")
    suffix = path.suffix.lower().lstrip(".")
    return Document(
        doc_id=document_id(path.name),
        source_path=str(path),
        title=_title_from_filename(path),
        text=body,
        doc_format=DocumentFormat.MD if suffix == "md" else DocumentFormat.TXT,
        page_count=0,
        content_sha256=content_hash(body),
        metadata={"filename": path.name},
    )


def is_synthetic(doc: Document) -> bool:
    """Does this document declare itself as fabricated sample data?

    Checked against the filename and the opening of the body, because the
    shipped sample corpus carries a banner in its first lines. The result
    is stored on the row and shown in the UI: fabricated text must never
    be presentable as real regulation.
    """
    haystack = f"{doc.metadata.get('filename', '')}\n{doc.text[:1500]}"
    return any(marker in haystack for marker in _SYNTHETIC_MARKERS)


def load_file(path: Path) -> Document:
    """Dispatch on extension, with a size guard."""
    settings = get_settings()
    suffix = path.suffix.lower()

    if suffix not in settings.supported_extension_set:
        raise CorpusError(
            f"Unsupported file type '{suffix}'. Supported: "
            f"{sorted(settings.supported_extension_set)}"
        )

    size_mb = path.stat().st_size / (1024 * 1024)
    if size_mb > settings.max_document_mb:
        raise CorpusError(
            f"{path.name} is {size_mb:.1f} MB, above the "
            f"{settings.max_document_mb} MB limit (MAX_DOCUMENT_MB). A document "
            "this large is usually a mistake; raise the limit deliberately if "
            "it is not."
        )

    if suffix == ".pdf":
        return load_pdf(path)
    return load_text(path)


def load_corpus(directory: str | Path | None = None) -> list[Document]:
    """Load every supported file in a directory.

    One unreadable file is logged and skipped; it does not abort the run.
    A corpus with nothing readable in it IS an error, and the message
    names the directory and what was found, because "no documents" with no
    further detail is the least helpful possible failure.
    """
    settings = get_settings()
    root = Path(directory) if directory else settings.corpus_path

    if not root.exists():
        raise CorpusError(
            f"Corpus directory not found: {root}\n"
            "Create it and add documents, or point CORPUS_DIR elsewhere. The "
            "repository ships a synthetic sample corpus at data/corpus/."
        )
    if not root.is_dir():
        raise CorpusError(f"CORPUS_DIR is not a directory: {root}")

    documents: list[Document] = []
    skipped: list[str] = []

    for path in sorted(root.iterdir()):
        if not path.is_file() or path.name.startswith("."):
            continue
        # A README in the corpus directory documents the corpus; it is not
        # part of it. Indexing it would put repository prose into the
        # retrieval pool, where it can be cited as though it were source
        # material — which is exactly the kind of quiet corruption the
        # evaluation harness would struggle to attribute.
        if path.stem.lower() in _NON_CORPUS_STEMS:
            log.debug("Skipping %s — documentation, not corpus", path.name)
            continue
        if path.suffix.lower() not in settings.supported_extension_set:
            if path.suffix.lower() not in {".json", ".jsonl", ".yml", ".yaml"}:
                skipped.append(f"{path.name} (unsupported type)")
            continue
        try:
            doc = load_file(path)
        except Exception as exc:
            log.error("Failed to load %s: %s", path.name, exc)
            skipped.append(f"{path.name} ({type(exc).__name__})")
            continue

        if not doc.text.strip():
            warning = doc.metadata.get("warning", "no extractable text")
            log.warning("Skipped %s — %s", path.name, warning)
            skipped.append(f"{path.name} ({warning})")
            continue

        documents.append(doc)
        log.info(
            "Loaded %s — %d chars, %d pages%s",
            path.name,
            doc.char_count,
            doc.page_count,
            " [synthetic]" if is_synthetic(doc) else "",
        )

    if not documents:
        present = [p.name for p in root.iterdir() if p.is_file()][:10]
        raise CorpusError(
            f"No readable documents in {root}.\n"
            f"Files present: {present or 'none'}\n"
            f"Skipped: {skipped or 'none'}\n"
            f"Supported extensions: {sorted(settings.supported_extension_set)}"
        )

    log.info("Corpus: %d documents loaded, %d skipped", len(documents), len(skipped))
    return documents
