"""The golden dataset: loading, validation and diagnosis.

This is the most valuable and least glamorous artefact in the repository.
Every number the harness reports is only as good as these labels, which is
why validation is a first-class feature rather than an afterthought.

**The bug this module exists to catch.** Changing the chunking strategy
changes every ``chunk_id``. Golden labels reference chunk ids. So after a
strategy change the labels stop resolving, recall silently collapses
toward zero, and the natural conclusion is "the retriever regressed". It
did not — the labels did. Without an explicit check, that diagnosis takes
hours and often ends in the wrong fix.

এই module-টা একটা নির্দিষ্ট ভুল ধরার জন্য: chunking strategy বদলালে সব
chunk_id বদলায়, তাই golden label আর মেলে না, recall শূন্যের দিকে নামে —
আর মনে হয় retriever নষ্ট হয়েছে। আসলে label-ই পুরোনো।

The JSONL file is the portable source of truth that lives in version
control; the database table is the operational copy with an edit history.
``clauselens golden sync`` moves between them in either direction.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import TypedDict

from src.common.logging import get_logger
from src.config import Settings, get_settings
from src.constants import (
    MIN_RECOMMENDED_GOLDEN_QUESTIONS,
    MIN_UNANSWERABLE_RATIO,
)
from src.exceptions import GoldenDatasetError
from src.harness.schemas import (
    GoldenQuestion,
    GoldenValidationIssue,
    GoldenValidationReport,
)

log = get_logger(__name__)


def load_golden(path: str | Path | None = None) -> list[GoldenQuestion]:
    """Load labelled questions from a JSONL file, one object per line.

    A malformed line is reported with its line number and skipped, so one
    bad edit does not make the whole dataset unloadable. A file with no
    valid questions IS an error — running an evaluation against nothing
    would report a meaningless 0.0 for every metric.
    """
    settings = get_settings()
    file_path = Path(path) if path else settings.golden_file

    if not file_path.exists():
        raise GoldenDatasetError(
            f"Golden dataset not found: {file_path}\n"
            "Create it with `clauselens golden label`, or copy the sample set "
            "shipped at data/golden/questions.jsonl."
        )

    questions: list[GoldenQuestion] = []
    errors: list[str] = []
    seen_qids: set[str] = set()

    for line_number, raw_line in enumerate(
        file_path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        line = raw_line.strip()
        # '#' comments are permitted: a maintainer annotating why a label
        # is the way it is should not have to delete the note to run.
        if not line or line.startswith("#"):
            continue
        try:
            question = GoldenQuestion(**json.loads(line))
        except Exception as exc:
            errors.append(f"line {line_number}: {exc}")
            continue

        if question.qid in seen_qids:
            # A duplicate qid would be scored twice and weight that
            # question double in every mean.
            errors.append(f"line {line_number}: duplicate qid '{question.qid}'")
            continue

        seen_qids.add(question.qid)
        questions.append(question)

    for message in errors:
        log.error("Golden dataset %s", message)

    if not questions:
        raise GoldenDatasetError(
            f"No valid questions in {file_path}. Problems found:\n  "
            + "\n  ".join(errors or ["file is empty"])
        )

    log.info(
        "Loaded %d golden questions from %s (%d answerable, %d abstention tests)",
        len(questions),
        file_path.name,
        sum(1 for q in questions if q.is_answerable),
        sum(1 for q in questions if not q.is_answerable),
    )
    return questions


def save_golden(questions: list[GoldenQuestion], path: str | Path | None = None) -> Path:
    """Write questions back to JSONL, sorted by qid.

    Sorting makes the file's diff meaningful: without it, re-exporting
    after editing one label rewrites the whole file and the change is
    invisible in review.
    """
    settings = get_settings()
    file_path = Path(path) if path else settings.golden_file
    file_path.parent.mkdir(parents=True, exist_ok=True)

    lines = [
        json.dumps(question.model_dump(), ensure_ascii=False, separators=(",", ":"))
        for question in sorted(questions, key=lambda q: q.qid)
    ]
    file_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    log.info("Wrote %d golden questions to %s", len(questions), file_path)
    return file_path


def validate_golden(
    questions: list[GoldenQuestion],
    known_chunk_ids: set[str],
    known_doc_ids: set[str] | None = None,
    *,
    settings: Settings | None = None,
) -> GoldenValidationReport:
    """Check the labels against the live index and against good practice.

    Two classes of finding, kept separate:

    **Errors** — a referenced chunk id is not in the index. The dataset
    cannot measure retrieval correctly in this state, and the report is
    marked invalid.

    **Warnings** — the set is smaller than recommended, or has too few
    abstention tests, or a category has only one question. These do not
    invalidate the numbers; they bound how much the numbers can support.
    """
    s = settings or get_settings()
    known_docs = known_doc_ids or {chunk_id.split(":")[0] for chunk_id in known_chunk_ids}

    issues: list[GoldenValidationIssue] = []
    missing_chunk_refs = 0

    for question in questions:
        missing_chunks = [
            chunk_id for chunk_id in question.relevant_chunk_ids if chunk_id not in known_chunk_ids
        ]
        missing_docs = [doc_id for doc_id in question.relevant_doc_ids if doc_id not in known_docs]

        problem = ""
        if question.is_answerable and not (
            question.relevant_chunk_ids or question.relevant_doc_ids
        ):
            # Recall divides by the size of the relevant set. An answerable
            # question with no labels contributes a guaranteed zero and
            # looks exactly like a retrieval failure.
            problem = "answerable but has no relevant_chunk_ids or relevant_doc_ids"
        elif not question.is_answerable and question.relevant_chunk_ids:
            problem = "marked unanswerable but has relevant chunk labels"

        if missing_chunks or missing_docs or problem:
            missing_chunk_refs += len(missing_chunks)
            issues.append(
                GoldenValidationIssue(
                    qid=question.qid,
                    missing_chunk_ids=missing_chunks,
                    missing_doc_ids=missing_docs,
                    problem=problem,
                )
            )

    answerable = sum(1 for q in questions if q.is_answerable)
    unanswerable = len(questions) - answerable
    unanswerable_ratio = round(unanswerable / len(questions), 4) if questions else 0.0

    warnings: list[str] = []
    if len(questions) < MIN_RECOMMENDED_GOLDEN_QUESTIONS:
        warnings.append(
            f"Only {len(questions)} questions. Below ~"
            f"{MIN_RECOMMENDED_GOLDEN_QUESTIONS}, a single mislabelled item "
            "moves a metric by several percentage points and differences "
            "between configurations stop being distinguishable from noise."
        )
    if unanswerable_ratio < MIN_UNANSWERABLE_RATIO:
        warnings.append(
            f"Only {unanswerable_ratio:.0%} of questions are unanswerable "
            f"(target ~{MIN_UNANSWERABLE_RATIO:.0%}). Without enough of them "
            "the abstention rate is unmeasured, and a system that always "
            "answers scores identically to one that knows when to stop."
        )

    category_counts = Counter(q.category for q in questions)
    thin_categories = [name for name, count in category_counts.items() if count < 2]
    if thin_categories:
        warnings.append(
            "Categories with a single question (per-category scores for these "
            f"are anecdotes, not measurements): {', '.join(sorted(thin_categories))}"
        )

    if missing_chunk_refs:
        warnings.append(
            f"{missing_chunk_refs} referenced chunk id(s) are absent from the "
            f"index. The usual cause is a chunking-strategy change: ids are "
            f"strategy-specific, so labels written for one strategy do not "
            f"resolve under another. Current strategy: '{s.chunking_strategy}'. "
            "Either re-ingest with the original strategy, or re-label."
        )

    report = GoldenValidationReport(
        total_questions=len(questions),
        answerable=answerable,
        unanswerable=unanswerable,
        unanswerable_ratio=unanswerable_ratio,
        questions_with_missing_chunks=sum(1 for i in issues if i.missing_chunk_ids),
        missing_chunk_refs=missing_chunk_refs,
        issues=issues[:25],
        warnings=warnings,
        is_valid=not issues,
    )

    if not report.is_valid:
        log.warning(
            "Golden set validation found %d issue(s), %d missing chunk reference(s)",
            len(issues),
            missing_chunk_refs,
        )
    for message in warnings:
        log.warning("Golden set: %s", message)

    return report


def filter_questions(
    questions: list[GoldenQuestion],
    *,
    category: str | None = None,
    limit: int | None = None,
    answerable_only: bool = False,
) -> list[GoldenQuestion]:
    """Subset the golden set.

    ``limit`` truncates in qid order rather than sampling randomly, so two
    runs with the same limit score the same questions and remain
    comparable. A random subset would make every run's numbers slightly
    different for no reason.

    limit থাকলে qid অনুসারে কাটা হয়, random নয় — নইলে প্রতিবার আলাদা
    প্রশ্ন নিয়ে আলাদা ফলাফল আসবে, আর তুলনা করা যাবে না।
    """
    selected = list(questions)
    if category:
        selected = [q for q in selected if q.category == category]
    if answerable_only:
        selected = [q for q in selected if q.is_answerable]
    selected.sort(key=lambda q: q.qid)
    if limit:
        selected = selected[:limit]
    return selected


class GoldenComposition(TypedDict):
    """The shape ``summarise`` returns.

    A ``TypedDict`` rather than a bare ``dict[str, object]`` because both
    callers index it by key and then use the value: the CLI iterates
    ``by_category`` and the API serialises the whole thing. Typed as
    ``object`` every read needs a cast, and a renamed key fails at
    runtime in a rendering function instead of at the type check.

    দুইজন caller-ই key ধরে পড়ে — তাই key-গুলোর type এখানে লেখা আছে।
    """

    total: int
    answerable: int
    unanswerable: int
    by_category: dict[str, int]
    by_difficulty: dict[str, int]
    multi_chunk: int
    mean_expected_points: float


def summarise(questions: list[GoldenQuestion]) -> GoldenComposition:
    """Composition of the dataset, for the UI and the CLI."""
    return {
        "total": len(questions),
        "answerable": sum(1 for q in questions if q.is_answerable),
        "unanswerable": sum(1 for q in questions if not q.is_answerable),
        "by_category": dict(Counter(q.category for q in questions)),
        "by_difficulty": dict(Counter(q.difficulty for q in questions)),
        "multi_chunk": sum(1 for q in questions if len(q.relevant_chunk_ids) > 1),
        "mean_expected_points": (
            round(sum(len(q.expected_answer_points) for q in questions) / len(questions), 2)
            if questions
            else 0.0
        ),
    }
