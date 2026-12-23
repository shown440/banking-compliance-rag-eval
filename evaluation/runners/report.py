"""Turning results into a report, and a report into a verdict.

Kept separate from the runner that produces the results, because a report
is read far more often than it is generated — and because the same shape
has to serve the terminal, the JSON artefact and CI's pass/fail.

**Unmeasurable is not failed.** Results carrying ``measurable: False`` are
counted and reported, never averaged in as zeros. Averaging them would
make a benchmark look worse the more abstention questions it contains,
which is exactly backwards.

"মাপা যায়নি" আর "ব্যর্থ" এক নয়। শূন্য ধরে গড় করলে abstention প্রশ্ন যত
বেশি, স্কোর তত খারাপ দেখাত — যা সম্পূর্ণ উল্টো।
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from statistics import mean

from src.evaluation.schemas import EvaluationResult

REPORTS_DIR = Path(__file__).resolve().parents[1] / "reports"


@dataclass(frozen=True, slots=True)
class MetricSummary:
    """One metric, aggregated across every sample it could be measured on."""

    metric_key: str
    mean_score: float
    measured: int
    unmeasurable: int
    threshold: float | None
    passed: bool | None

    @property
    def verdict(self) -> str:
        if self.passed is None:
            return "no threshold"
        return "pass" if self.passed else "FAIL"


def summarise(
    results: list[EvaluationResult], thresholds: dict[str, float] | None = None
) -> list[MetricSummary]:
    """Aggregate per metric, keeping measurable and unmeasurable apart."""
    thresholds = thresholds or {}
    buckets: dict[str, list[EvaluationResult]] = defaultdict(list)
    for r in results:
        buckets[r.metric_key].append(r)

    out: list[MetricSummary] = []
    for key, rows in sorted(buckets.items()):
        measurable = [r for r in rows if r.details.get("measurable", True)]
        scores = [r.score for r in measurable]
        value = mean(scores) if scores else 0.0
        threshold = thresholds.get(key)

        # An inverted metric: a LOWER value is better, so the comparison
        # must flip. Getting this backwards would report a guardrail
        # breach as a pass.
        lower_is_better = key in {"unsupported_amount_rate", "over_abstention_rate"}
        if threshold is None or not scores:
            passed = None
        elif lower_is_better:
            passed = value <= threshold
        else:
            passed = value >= threshold

        out.append(
            MetricSummary(
                metric_key=key,
                mean_score=value,
                measured=len(measurable),
                unmeasurable=len(rows) - len(measurable),
                threshold=threshold,
                passed=passed,
            )
        )
    return out


def render(summaries: list[MetricSummary]) -> str:
    """A fixed-width table for the terminal and for CI logs."""
    header = f"{'metric':<28}{'mean':>8}{'thr':>8}{'n':>6}{'n/a':>6}  verdict"
    lines = [header, "-" * len(header)]
    for s in summaries:
        thr = f"{s.threshold:.3f}" if s.threshold is not None else "   —"
        lines.append(
            f"{s.metric_key:<28}{s.mean_score:>8.3f}{thr:>8}"
            f"{s.measured:>6}{s.unmeasurable:>6}  {s.verdict}"
        )
    return "\n".join(lines)


def write(summaries: list[MetricSummary], results: list[EvaluationResult], label: str) -> Path:
    """Persist the full report, timestamped, and return its path.

    Per-sample results are kept alongside the aggregate. An aggregate on
    its own cannot answer "which question regressed?", which is the first
    thing anyone asks when a number moves.
    """
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    path = REPORTS_DIR / f"{label}-{stamp}.json"
    path.write_text(
        json.dumps(
            {
                "label": label,
                "generated_at": stamp,
                "summary": [
                    {
                        "metric": s.metric_key,
                        "mean": round(s.mean_score, 6),
                        "threshold": s.threshold,
                        "measured": s.measured,
                        "unmeasurable": s.unmeasurable,
                        "verdict": s.verdict,
                    }
                    for s in summaries
                ],
                "results": [r.model_dump(mode="json") for r in results],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return path


def failed(summaries: list[MetricSummary]) -> list[str]:
    """Metrics that breached their threshold — CI's exit condition."""
    return [s.metric_key for s in summaries if s.passed is False]
