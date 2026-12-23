"""Three chunking strategies, so the ablation study can decide between them.

Most RAG projects pick a chunk size, never revisit it, and cannot say why.
This module implements three genuinely different approaches and lets the
evaluation harness choose — because the right answer depends on the
corpus, and on regulatory text in particular:

``fixed``      a sliding character window. Fast, predictable, and it
               splits mid-clause. On legal text that can sever a condition
               from its exception, which inverts the meaning of the
               passage that gets retrieved.
``recursive``  splits on paragraph → sentence → word, so a boundary lands
               at a natural pause. Better prose, still structure-blind.
``section``    follows the document's own numbered provisions. A chunk is
               then a complete, quotable provision — which is the unit a
               compliance officer actually cites.

``section`` is the default, and the ablation table in the README reports
what that choice is worth in measured terms rather than asserting it.

তিনটা strategy আছে কারণ কোনটা ভালো সেটা corpus-নির্ভর। আমরা অনুমান করি না,
মেপে দেখি — ablation study সেটাই করে।
"""

from __future__ import annotations

import re
import statistics

from src.common.hashing import content_hash
from src.common.logging import get_logger
from src.config import get_settings
from src.rag.constants import ChunkingStrategy
from src.rag.schemas import Chunk, Document

log = get_logger(__name__)

#: Matches the page sentinel the loader injected.
PAGE_MARKER = re.compile(r"\[\[PAGE:(\d+)\]\]")

#: Numbered-provision headings as they actually appear in regulatory text:
#:   "4.2", "4.2.1", "Section 4.2", "Article 12", "Clause 3(a)", "Rule 7."
#: Anchored to line start, because a bare "4.2" inside a sentence is a
#: cross-reference to a provision, not the beginning of one. Matching those
#: would shatter the document into fragments at every citation.
SECTION_HEADING = re.compile(
    r"^[ \t]*(?:(?:Section|Article|Clause|Para(?:graph)?|Rule|Regulation)\s+)?"
    r"(\d+(?:\.\d+)*(?:\([a-z0-9]+\))?)"
    r"[.:)\-—]?\s+"
    r"(\S.{0,118})$",
    re.IGNORECASE | re.MULTILINE,
)

#: Markdown ATX headings — the sample corpus and most converted documents
#: use them, and they carry the same structural intent as a numbered
#: provision.
MARKDOWN_HEADING = re.compile(r"^(#{1,6})\s+(\S.{0,118})$", re.MULTILINE)


def _page_at(text: str, position: int) -> int | None:
    """The page in effect at a character offset.

    Scans forward from the start rather than backward, because
    ``re.finditer`` has no reverse form; the cost is linear in offset but
    this runs once per chunk on text already in memory.
    """
    last: int | None = None
    for match in PAGE_MARKER.finditer(text, 0, position + 1):
        last = int(match.group(1))
    return last


def _clean(text: str) -> str:
    """Strip page sentinels and collapse runs of blank lines."""
    without_markers = PAGE_MARKER.sub("", text)
    return re.sub(r"\n{3,}", "\n\n", without_markers).strip()


def _build(
    doc: Document,
    *,
    body: str,
    index: int,
    strategy: ChunkingStrategy,
    page: int | None = None,
    section: str | None = None,
    heading: str | None = None,
    char_start: int = 0,
    char_end: int = 0,
) -> Chunk:
    """Single construction point for every chunk, from every strategy.

    Centralised so the id format, the content hash and the metadata shape
    are guaranteed identical across strategies. Three near-copies of this
    logic is how chunk ids start disagreeing between code paths, and a
    chunk id that disagrees with a golden label is an invisible bug.
    """
    return Chunk(
        chunk_id=Chunk.build_id(doc.doc_id, strategy, index),
        doc_id=doc.doc_id,
        doc_title=doc.title,
        text=body,
        index=index,
        page=page,
        section=section,
        section_heading=heading,
        char_start=char_start,
        char_end=char_end,
        strategy=strategy,
        content_sha256=content_hash(body),
        metadata={"strategy": str(strategy)},
    )


# ── Strategy 1: fixed window ──────────────────────────────────────────


def chunk_fixed(doc: Document, size: int, overlap: int) -> list[Chunk]:
    """Sliding character window with overlap.

    The baseline every RAG tutorial uses. Included not because it is good
    but because the ablation needs a floor to measure the others against —
    and occasionally, on unstructured text, it wins, which is worth knowing.

    Overlap exists so that a sentence straddling a boundary appears whole
    in at least one chunk.
    """
    text = doc.text
    step = max(size - overlap, 1)
    chunks: list[Chunk] = []
    index = 0
    position = 0
    min_chars = get_settings().min_chunk_chars

    while position < len(text):
        window = text[position : position + size]
        body = _clean(window)
        # Short tail fragments are dropped: they occupy a retrieval slot
        # while carrying almost no information.
        if len(body) >= min_chars:
            chunks.append(
                _build(
                    doc,
                    body=body,
                    index=index,
                    strategy=ChunkingStrategy.FIXED,
                    page=_page_at(text, position),
                    char_start=position,
                    char_end=min(position + size, len(text)),
                )
            )
            index += 1
        position += step

    return chunks


# ── Strategy 2: recursive separators ──────────────────────────────────


def _split_recursive(text: str, size: int, separators: list[str]) -> list[str]:
    """Split on progressively finer separators until pieces fit.

    Greedy accumulation: adjacent fragments are merged while they still
    fit, so a document of short paragraphs produces reasonably sized
    chunks instead of one chunk per paragraph.
    """
    if len(text) <= size:
        return [text] if text.strip() else []
    if not separators:
        # No separator left: hard-split rather than return an oversized
        # piece, which would later overflow the model's context window.
        return [text[i : i + size] for i in range(0, len(text), size)]

    separator, rest = separators[0], separators[1:]
    pieces: list[str] = []
    buffer = ""

    for fragment in text.split(separator):
        candidate = f"{buffer}{separator}{fragment}" if buffer else fragment
        if len(candidate) <= size:
            buffer = candidate
            continue
        if buffer:
            pieces.append(buffer)
            buffer = ""
        if len(fragment) <= size:
            buffer = fragment
        else:
            pieces.extend(_split_recursive(fragment, size, rest))

    if buffer:
        pieces.append(buffer)
    return [p for p in pieces if p.strip()]


def chunk_recursive(doc: Document, size: int, overlap: int) -> list[Chunk]:
    """Split at natural boundaries, then stitch overlap back on.

    Overlap is taken as the tail of the PREVIOUS piece, truncated at a
    word boundary so the prepended context does not start mid-word. A
    chunk beginning "...tion shall report" reads as corrupted text to both
    a person and a model.
    """
    text = doc.text
    pieces = _split_recursive(text, size, ["\n\n", "\n", ". ", " "])
    min_chars = get_settings().min_chunk_chars

    chunks: list[Chunk] = []
    cursor = 0
    index = 0

    for position_in_list, piece in enumerate(pieces):
        body = _clean(piece)
        if len(body) < min_chars:
            continue

        # Locate the piece in the original text to recover its page.
        # The probe is a prefix of the raw piece; `find` from the cursor
        # keeps this linear overall instead of quadratic.
        probe = piece[:60].strip()
        found = text.find(probe, cursor) if probe else -1
        char_start = found if found >= 0 else cursor

        if position_in_list > 0 and overlap > 0:
            previous = _clean(pieces[position_in_list - 1])
            tail = previous[-overlap:]
            # Trim a leading partial word off the carried-over tail.
            if " " in tail:
                tail = tail[tail.index(" ") + 1 :]
            if tail:
                body = f"{tail} {body}".strip()

        chunks.append(
            _build(
                doc,
                body=body,
                index=index,
                strategy=ChunkingStrategy.RECURSIVE,
                page=_page_at(text, char_start),
                char_start=char_start,
                char_end=char_start + len(piece),
            )
        )
        index += 1
        cursor = max(char_start + len(piece) - overlap, cursor + 1)

    return chunks


# ── Strategy 3: section-aware ─────────────────────────────────────────


def _looks_like_heading(heading_text: str) -> bool:
    r"""Does the text after a number read as a heading, or as prose?

    This filter exists because of two false positives that the numbered
    pattern cannot distinguish on its own, both of which were observed on
    real regulatory text and both of which are actively harmful:

    1. **An ordered list inside a provision.**
       ``3.5 Enhanced due diligence ... shall comprise:``
       ``  1. approval of the relationship by senior management;``
       The list item matches ``^\s*(\d+)[.)]\s+(text)``. Treating it as a
       new provision severs the enumeration from the stem that gives it
       meaning — which is precisely what section chunking exists to prevent.

    2. **A cross-reference at the start of a line.**
       ``...required under section 4.1 or``
       ``section 4.3 shall be liable to a fine of...``
       Here "4.3" begins a line but introduces nothing; it points
       elsewhere. Splitting here puts a penalty clause under the wrong
       section label, so the resulting CITATION is wrong — worse than a
       bad chunk boundary, because it is wrong in a way a reader trusts.

    The discriminator: a heading begins with a capital letter, prose
    continues in lower case. Crude, but it costs nothing, it is
    inspectable, and the fallback when it rejects everything is recursive
    chunking rather than failure.

    দুইটা বাস্তব সমস্যা: (১) provision-এর ভিতরের numbered list, (২) লাইনের
    শুরুতে থাকা cross-reference। দুটোই নতুন section বলে ভুল হয়, আর দ্বিতীয়টা
    ভুল citation তৈরি করে — যেটা পাঠক বিশ্বাস করে ফেলে।
    """
    stripped = heading_text.strip().lstrip("*_`\"'(")
    if not stripped:
        return False
    for character in stripped:
        if character.isalpha():
            return character.isupper()
        if character.isdigit():
            # "4.2 10,00,000 or above" — a figure, not a heading.
            return False
    return False


def _find_headings(text: str) -> list[tuple[int, str, str]]:
    """Locate provision headings as ``(offset, label, heading_text)``.

    Numbered provisions and Markdown headings are both collected and then
    merged in document order, because a converted document commonly has
    ``## 4. Reporting Obligations`` — structure expressed twice, and
    missing either form fragments the document.

    Numbered matches are additionally filtered by :func:`_looks_like_heading`.
    Markdown headings are NOT filtered: ``##`` is an explicit, unambiguous
    declaration of structure by the document's author, and second-guessing
    it would be presumptuous.
    """
    found: list[tuple[int, str, str]] = []

    for match in SECTION_HEADING.finditer(text):
        heading_text = match.group(2).strip()
        if not _looks_like_heading(heading_text):
            continue
        found.append((match.start(), match.group(1), heading_text))

    for match in MARKDOWN_HEADING.finditer(text):
        heading_text = match.group(2).strip()
        # "## 4.2 Cash Transactions" — prefer the document's own numbering
        # as the label, so the citation reads §4.2 rather than a synthetic id.
        numbered = re.match(r"^(\d+(?:\.\d+)*(?:\([a-z0-9]+\))?)[.:)\-—]?\s+(.*)$", heading_text)
        if numbered:
            found.append((match.start(), numbered.group(1), numbered.group(2).strip()))
        else:
            found.append((match.start(), "", heading_text))

    # De-duplicate by offset: a Markdown heading that is also a numbered
    # provision matches both patterns at the same position.
    unique: dict[int, tuple[int, str, str]] = {}
    for item in sorted(found, key=lambda x: (x[0], not x[1])):
        unique.setdefault(item[0], item)
    return sorted(unique.values(), key=lambda x: x[0])


def _split_oversized(body: str, max_chars: int) -> list[str]:
    """Break a too-long provision on paragraph boundaries.

    Paragraphs, not sentences: within a single provision the paragraph is
    the smallest unit that still reads as a complete rule.
    """
    if len(body) <= max_chars:
        return [body]

    pieces: list[str] = []
    buffer = ""
    for paragraph in body.split("\n\n"):
        candidate = f"{buffer}\n\n{paragraph}" if buffer else paragraph
        if len(candidate) <= max_chars:
            buffer = candidate
        else:
            if buffer:
                pieces.append(buffer)
            # A single paragraph over the limit is hard-split; rare, and
            # better than emitting a chunk that will not fit the context.
            if len(paragraph) > max_chars:
                pieces.extend(
                    paragraph[i : i + max_chars] for i in range(0, len(paragraph), max_chars)
                )
                buffer = ""
            else:
                buffer = paragraph
    if buffer:
        pieces.append(buffer)
    return pieces


def chunk_by_section(doc: Document, max_chars: int, fallback_size: int = 800) -> list[Chunk]:
    """Respect the document's own provision structure.

    Regulatory text is written as numbered provisions, and a provision is
    what gets cited. Keeping one whole means a retrieved chunk is a
    complete, quotable rule rather than a fragment that has lost its
    exceptions clause.

    An oversized provision is split, but **every piece keeps the section
    label** — labelled ``4.2 (2/3)`` — so the citation remains legally
    correct even when the text had to be divided.

    When no structure is detectable, this falls back to recursive chunking
    rather than failing. Silent failure would be worse: the strategy would
    appear to work while producing one chunk for the whole document.
    """
    text = doc.text
    headings = _find_headings(text)
    min_chars = get_settings().min_chunk_chars

    if not headings:
        log.info(
            "%s: no section structure detected — falling back to recursive chunking. "
            "If the document IS structured, the heading pattern needs widening.",
            doc.title,
        )
        return chunk_recursive(doc, fallback_size, overlap=100)

    # Text before the first heading: a preamble, title page or scope
    # statement. Kept, because "these guidelines apply to..." is itself
    # frequently the answer to a question about scope.
    boundaries: list[tuple[int, int, str, str]] = []
    if headings[0][0] > 0:
        boundaries.append((0, headings[0][0], "preamble", ""))

    for position, (offset, label, heading_text) in enumerate(headings):
        end = headings[position + 1][0] if position + 1 < len(headings) else len(text)
        boundaries.append((offset, end, label, heading_text))

    chunks: list[Chunk] = []
    index = 0

    for start, end, label, heading_text in boundaries:
        body = _clean(text[start:end])
        if len(body) < min_chars:
            continue

        pieces = _split_oversized(body, max_chars)
        total = len(pieces)
        page = _page_at(text, start)

        for part_number, piece in enumerate(pieces, start=1):
            section_label = label or None
            if section_label and total > 1:
                section_label = f"{label} ({part_number}/{total})"
            chunks.append(
                _build(
                    doc,
                    body=piece,
                    index=index,
                    strategy=ChunkingStrategy.SECTION,
                    page=page,
                    section=section_label,
                    heading=heading_text or None,
                    char_start=start,
                    char_end=end,
                )
            )
            index += 1

    return chunks


# ── Dispatch ──────────────────────────────────────────────────────────


#: Below this a body really is an artefact — a stray heading, a page
#: number — rather than content. Distinct from MIN_CHUNK_CHARS, which
#: filters FRAGMENTS produced by splitting.
ABSOLUTE_MIN_CHARS = 20


def chunk_document(
    doc: Document,
    strategy: str | ChunkingStrategy | None = None,
    size: int | None = None,
    overlap: int | None = None,
) -> list[Chunk]:
    """Chunk one document with the named strategy.

    Guarantees that a document with real content always yields at least
    one chunk. ``MIN_CHUNK_CHARS`` exists to drop short FRAGMENTS left
    over from splitting, which occupy a retrieval slot while carrying
    almost no information. Applied without this guard it also discards a
    document that is simply short — a one-paragraph circular, a brief
    amendment — making it silently unindexable and therefore invisible to
    both retrieval and the golden-set validator.

    A short document is not noise. "Records shall be retained for five
    years." is 41 characters and is a complete, citable provision.

    MIN_CHUNK_CHARS-এর কাজ হলো ভাঙার পর থেকে যাওয়া ছোট টুকরো বাদ দেওয়া।
    কিন্তু সেটা নির্বিচারে লাগালে একটা স্বভাবতই ছোট ডকুমেন্টও বাদ পড়ে যায়
    — কোনো error ছাড়াই, আর তখন সেটা retrieve-ও হয় না, validator-ও ধরে না।
    """
    settings = get_settings()
    chosen = ChunkingStrategy(str(strategy or settings.chunking_strategy))
    chunk_size = size or settings.chunk_size
    chunk_overlap = overlap if overlap is not None else settings.chunk_overlap

    if chunk_overlap >= chunk_size:
        raise ValueError(f"overlap ({chunk_overlap}) must be smaller than size ({chunk_size})")

    if chosen is ChunkingStrategy.FIXED:
        chunks = chunk_fixed(doc, chunk_size, chunk_overlap)
    elif chosen is ChunkingStrategy.RECURSIVE:
        chunks = chunk_recursive(doc, chunk_size, chunk_overlap)
    else:
        chunks = chunk_by_section(doc, settings.section_max_chars, fallback_size=chunk_size)

    if chunks:
        return chunks

    # Nothing survived the fragment filter, but the document may still
    # hold content worth indexing. Emit it whole rather than dropping it.
    body = _clean(doc.text)
    if len(body) < ABSOLUTE_MIN_CHARS:
        log.warning(
            "%s has no indexable content (%d chars after cleaning) — skipped",
            doc.title,
            len(body),
        )
        return []

    log.info(
        "%s is shorter than MIN_CHUNK_CHARS (%d chars) — indexing it as a "
        "single chunk rather than discarding the document",
        doc.title,
        len(body),
    )
    return [
        _build(
            doc,
            body=body,
            index=0,
            strategy=chosen,
            page=_page_at(doc.text, 0),
            char_start=0,
            char_end=len(doc.text),
        )
    ]


def chunk_corpus(
    documents: list[Document],
    strategy: str | ChunkingStrategy | None = None,
    size: int | None = None,
    overlap: int | None = None,
) -> list[Chunk]:
    """Chunk a whole corpus and log the resulting size distribution.

    The distribution is logged because it is the fastest way to catch a
    misfiring strategy: if ``section`` yields a mean of 40,000 characters,
    the heading pattern is not matching and every chunk is a whole
    document. The metrics would reveal that eventually; one log line
    reveals it immediately.
    """
    chunks: list[Chunk] = []
    for doc in documents:
        produced = chunk_document(doc, strategy, size, overlap)
        if not produced:
            log.warning("%s produced no chunks — document may be too short", doc.title)
        chunks.extend(produced)

    if chunks:
        lengths = [c.char_count for c in chunks]
        log.info(
            "Chunked %d documents → %d chunks (%s): mean %d, median %d, min %d, max %d chars",
            len(documents),
            len(chunks),
            chunks[0].strategy,
            int(statistics.mean(lengths)),
            int(statistics.median(lengths)),
            min(lengths),
            max(lengths),
        )
    return chunks
