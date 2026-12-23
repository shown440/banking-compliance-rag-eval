"""Evaluation-harness vocabulary: run modes and run lifecycle states.

``EvalMode`` separates the free measurement from the paid one, which is
why a reviewer can reproduce every retrieval number at zero cost.

retrieval-only মাপা বিনামূল্যে, full evaluation-এ inference খরচ হয় —
তাই দুটো আলাদা mode।
"""

from __future__ import annotations

from enum import StrEnum


class EvalMode(StrEnum):
    """Retrieval-only evaluation is free; full evaluation costs inference."""

    RETRIEVAL_ONLY = "retrieval_only"
    FULL = "full"


class RunStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    ABORTED_COST_GUARD = "aborted_cost_guard"
