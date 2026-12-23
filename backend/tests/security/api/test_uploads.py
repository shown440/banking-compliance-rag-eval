"""Upload validation — the checks, and what each one prevents.

An upload endpoint on a RAG system is a path from a stranger's file into
the text a model quotes back as regulation. Each test below names the
consequence of the check it covers failing, because "validates input" is
not a reason anyone can review.

python-multipart is not needed here: the validation takes a byte stream
and a filename, so it is tested directly. The HTTP wiring is covered by
the integration suite.
"""

from __future__ import annotations

import io
from pathlib import Path

import pytest

from src.corpus.uploads import ALLOWED_SUFFIXES, safe_filename, store_upload
from src.exceptions import ValidationError


@pytest.fixture
def corpus(tmp_path: Path) -> Path:
    directory = tmp_path / "corpus"
    directory.mkdir()
    return directory


def put(corpus: Path, name: str, data: bytes, *, max_bytes: int = 1024 * 1024):
    return store_upload(io.BytesIO(data), name, corpus_dir=corpus, max_bytes=max_bytes)


MARKDOWN = b"# SYNTHETIC - Test Circular\n\nA provision. BDT 10,00,000.\n"


class TestFilename:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("circular.md", "circular.md"),
            ("Circular 26 of 2019.md", "Circular-26-of-2019.md"),
            ("../../etc/passwd.txt", "passwd.txt"),
            ("..\\..\\windows\\system32\\x.txt", "x.txt"),
            ("weird:|name?.md", "weird-name.md"),
            ("UPPER.MD", "UPPER.md"),
        ],
    )
    def test_reduces_a_client_name_to_a_safe_one(self, raw, expected):
        """The name becomes a path AND a doc id.

        Directory components in it are a write primitive; unstable
        characters in it make the doc id unstable, which breaks every
        golden label that referenced the document.
        """
        assert safe_filename(raw) == expected

    def test_rejects_a_name_with_no_extension(self):
        with pytest.raises(ValidationError, match="needs an extension"):
            safe_filename("circular")

    def test_rejects_a_name_with_nothing_usable_left(self):
        """Better to refuse than to invent a name nobody can find again."""
        with pytest.raises(ValidationError, match="usable filename"):
            safe_filename("???.md")

    def test_truncates_a_very_long_name_but_keeps_the_extension(self):
        result = safe_filename("a" * 400 + ".md")
        assert result.endswith(".md")
        assert len(result) <= 124


class TestTypeChecks:
    def test_accepts_the_allowed_formats(self, corpus):
        for suffix in sorted(ALLOWED_SUFFIXES):
            data = b"%PDF-1.7\n trailer" if suffix == ".pdf" else MARKDOWN
            stored = put(corpus, f"doc{suffix}", data)
            assert stored.path.exists()

    @pytest.mark.parametrize("name", ["payload.exe", "script.sh", "notes.docx", "a.zip"])
    def test_refuses_anything_else(self, corpus, name):
        """An allow-list, not a deny-list.

        A deny-list is a list of the formats someone already thought of.
        """
        with pytest.raises(ValidationError, match="Unsupported file type"):
            put(corpus, name, b"whatever")

    def test_refuses_a_pdf_that_is_not_a_pdf(self, corpus):
        """Mislabelled content fails inside the parser otherwise.

        The error then points at the extractor, and the person debugging
        it looks in the wrong place.
        """
        with pytest.raises(ValidationError, match="do not look like"):
            put(corpus, "fake.pdf", b"This is plain text, not a PDF.")

    def test_refuses_a_binary_wearing_a_text_extension(self, corpus):
        with pytest.raises(ValidationError, match="do not look like"):
            put(corpus, "sneaky.txt", b"MZ\x00\x00\x90binary\x00payload")

    def test_accepts_utf8_text_with_non_ascii_content(self, corpus):
        """The corpus is bilingual; Bengali text must not look binary."""
        bengali = "# SYNTHETIC\n\nনগদ লেনদেনের সীমা BDT ১৫,০০,০০০।\n".encode()
        stored = put(corpus, "bangla.md", bengali)
        assert stored.path.read_bytes() == bengali


class TestSizeAndContent:
    def test_counts_the_bytes_rather_than_trusting_a_header(self, corpus):
        """Content-Length is a claim by the client, not a measurement."""
        with pytest.raises(ValidationError, match="larger than"):
            put(corpus, "big.md", b"x" * 5000, max_bytes=1000)

    def test_refuses_an_empty_file(self, corpus):
        with pytest.raises(ValidationError, match="empty"):
            put(corpus, "empty.md", b"")

    def test_leaves_nothing_on_disk_when_a_check_fails(self, corpus):
        """A rejected upload must not need cleaning up.

        A partial file in the corpus directory would be picked up by the
        next ingest with no audit row explaining where it came from.
        """
        for name, data in [
            ("big.md", b"x" * 5000),
            ("fake.pdf", b"not a pdf"),
            ("empty.md", b""),
        ]:
            with pytest.raises(ValidationError):
                put(corpus, name, data, max_bytes=1000)
        assert list(corpus.iterdir()) == []

    def test_refuses_to_overwrite_an_existing_document(self, corpus):
        """Overwriting silently changes what a golden label refers to.

        The label still resolves — to different text. That is worse than
        a label that fails to resolve, because the metrics stay green.
        """
        put(corpus, "circular.md", MARKDOWN)
        with pytest.raises(ValidationError, match="already in the corpus"):
            put(corpus, "circular.md", MARKDOWN)

    def test_writes_inside_the_corpus_directory_and_nowhere_else(self, corpus):
        stored = put(corpus, "../../escape.md", MARKDOWN)
        assert stored.path.parent == corpus.resolve()
        assert stored.filename == "escape.md"
