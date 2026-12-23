"""The offline runner: samples in, report out, no application required.

Runs the free, deterministic suite over captured ``EvaluationSample``
records. It needs no database, no model and no network — which is what
makes it usable in CI on every push, and what makes the numbers it
produces reproducible by anyone who clones the repository.

কোনো database, model বা network লাগে না — তাই প্রতিটা push-এ CI-তে চলতে
পারে, আর যে কেউ clone করে একই সংখ্যা পাবে।

The judged suites are deliberately NOT here: they cost inference, so they
run behind the cost guard from the application's own harness.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import yaml

from evaluation.deterministic import citations, retrieval
from evaluation.runners import report
from src.evaluation.registry import get as get_metric
from src.evaluation.schemas import EvaluationResult, EvaluationSample

CONFIG_DIR = Path(__file__).resolve().parents[1] / "config"


def load_config(name: str) -> dict[str, Any]:
    return yaml.safe_load((CONFIG_DIR / name).read_text(encoding="utf-8")) or {}


def load_samples(path: Path) -> list[EvaluationSample]:
    """Read JSONL sample records.

    One object per line rather than one big array, so a long capture can
    be appended to while a run is in progress and a malformed line names
    its own line number.
    """
    samples: list[EvaluationSample] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            samples.append(EvaluationSample.model_validate_json(line))
        except Exception as exc:
            raise ValueError(f"{path}:{number}: {exc}") from exc
    return samples


def check_config() -> list[str]:
    """Every metric named in metrics.yaml must exist in the registry.

    This is the gate that keeps a typo from silently dropping a metric
    from a published report — the failure mode where the number simply
    stops appearing and nobody notices it is gone.

    বানান ভুল হলে metric চুপচাপ রিপোর্ট থেকে উধাও হয়ে যেত — এই গেটটাই
    সেটা আটকায়।
    """
    problems: list[str] = []
    metrics = load_config("metrics.yaml")
    for suite, keys in metrics.items():
        for key in keys or []:
            try:
                get_metric(key)
            except KeyError as exc:
                problems.append(f"metrics.yaml[{suite}]: {exc}")

    registered = {k for keys in metrics.values() for k in (keys or [])}
    for key in load_config("thresholds.yaml"):
        if key not in registered:
            problems.append(
                f"thresholds.yaml: {key!r} has a threshold but is in no suite, "
                "so the threshold is never applied."
            )
    return problems


def run(samples: list[EvaluationSample], k: int = 5) -> list[EvaluationResult]:
    """The deterministic suite over every sample."""
    config = load_config("metrics.yaml")
    keys = list(config.get("retrieval") or [])
    results = retrieval.score_all(samples, keys, k=k)
    for sample in samples:
        results.append(citations.citation_presence(sample))
        results.append(citations.citation_resolution(sample))
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=Path, help="JSONL of EvaluationSample records")
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--label", default="offline")
    parser.add_argument(
        "--check-config",
        action="store_true",
        help="Validate metrics.yaml and thresholds.yaml against the registry, then exit",
    )
    args = parser.parse_args(argv)

    problems = check_config()
    if problems:
        print("Configuration problems:", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        return 1
    if args.check_config:
        metrics = load_config("metrics.yaml")
        total = sum(len(v or []) for v in metrics.values())
        print(f"✓ metrics.yaml and thresholds.yaml agree with the registry ({total} metrics)")
        return 0

    if not args.samples:
        parser.error("--samples is required unless --check-config is given")
    samples = load_samples(args.samples)
    if not samples:
        print(f"No samples in {args.samples}", file=sys.stderr)
        return 1

    results = run(samples, k=args.k)
    summaries = report.summarise(results, load_config("thresholds.yaml"))
    print(report.render(summaries))
    path = report.write(summaries, results, args.label)
    print(f"\nreport: {path}")

    breached = report.failed(summaries)
    if breached:
        print(f"\nFAILED thresholds: {', '.join(breached)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
