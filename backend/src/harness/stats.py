"""Confidence intervals and significance testing.

This module is the difference between "hybrid retrieval scored higher" and
"hybrid retrieval is better". On a 40-question golden set those are not
the same claim, and almost every RAG write-up conflates them.

**Bootstrap confidence intervals.** Resample the per-question scores with
replacement a few thousand times, recompute the mean each time, and take
the 2.5th and 97.5th percentiles. Non-parametric, so it assumes nothing
about the distribution — which matters because retrieval metrics are
visibly not normal: recall@1 is a pile of zeros and ones, and MRR is
lumpy at 1, 0.5, 0.33.

**Paired permutation test.** Two configurations are evaluated on *the same
questions*, so the observations are paired. Under the null hypothesis the
two systems are interchangeable, meaning for each question the pair of
scores could equally have come from either system. Shuffle which member of
each pair belongs to which system a few thousand times, and see how often
the shuffled difference is at least as large as the observed one. That
proportion is the p-value.

Pairing is what buys the power. On 40 questions an unpaired test has
almost no chance of detecting a real 0.05 improvement, because the
between-question variance swamps it. The paired test removes that
variance entirely, because each question is compared only with itself.

একই প্রশ্নে দুই config পরীক্ষা করা হয়, তাই paired test — প্রশ্নভেদে যে
বড় তফাত থাকে সেটা বাদ পড়ে যায়, আর ৪০টা প্রশ্নেও আসল পার্থক্য ধরা পড়ে।

No SciPy dependency: both procedures are a loop over a random number
generator, and NumPy is already present. One fewer large dependency, and
the arithmetic stays inspectable.
"""

from __future__ import annotations

import math

import numpy as np

from src.common.logging import get_logger
from src.config import Settings, get_settings
from src.harness.schemas import ConfidenceInterval, SignificanceTest

log = get_logger(__name__)


def bootstrap_interval(
    scores: list[float],
    *,
    samples: int | None = None,
    level: float | None = None,
    seed: int | None = None,
    settings: Settings | None = None,
) -> ConfidenceInterval:
    """Percentile bootstrap interval for the mean of ``scores``.

    The seed is fixed by default, so the published interval is
    reproducible. An interval that moves between runs of the same data is
    not a result anybody can check.

    With fewer than two observations there is nothing to resample, so the
    interval collapses to the point estimate rather than being invented.
    """
    s = settings or get_settings()
    samples = samples or s.eval_bootstrap_samples
    level = level or s.eval_confidence_level
    seed = s.eval_random_seed if seed is None else seed

    if not scores:
        return ConfidenceInterval(mean=0.0, lower=0.0, upper=0.0, level=level, n=0)

    values = np.asarray(scores, dtype=np.float64)
    observed_mean = float(values.mean())

    if values.size < 2:
        return ConfidenceInterval(
            mean=round(observed_mean, 4),
            lower=round(observed_mean, 4),
            upper=round(observed_mean, 4),
            level=level,
            n=int(values.size),
        )

    rng = np.random.default_rng(seed)
    # One vectorised draw of shape (samples, n) rather than a Python loop:
    # 2,000 resamples of 40 values is a single NumPy operation.
    resampled = rng.choice(values, size=(samples, values.size), replace=True)
    means = resampled.mean(axis=1)

    tail = (1.0 - level) / 2.0
    lower = float(np.percentile(means, tail * 100))
    upper = float(np.percentile(means, (1.0 - tail) * 100))

    return ConfidenceInterval(
        mean=round(observed_mean, 4),
        lower=round(lower, 4),
        upper=round(upper, 4),
        level=level,
        n=int(values.size),
    )


def bootstrap_all(
    per_question: dict[str, list[float]],
    *,
    settings: Settings | None = None,
) -> dict[str, ConfidenceInterval]:
    """Bootstrap every metric in one pass."""
    s = settings or get_settings()
    if not s.eval_bootstrap_enabled:
        return {}
    return {name: bootstrap_interval(scores, settings=s) for name, scores in per_question.items()}


def cohens_d_paired(baseline: list[float], variant: list[float]) -> float:
    """Standardised effect size for paired samples.

    Reported alongside the p-value because statistical significance says
    only that a difference is probably real — not that it is worth having.
    On a large golden set a 0.005 improvement can be significant and
    entirely uninteresting. Convention: 0.2 small, 0.5 medium, 0.8 large.

    p-value বলে পার্থক্যটা সত্যি কি না; effect size বলে সেটা বড় কি না।
    দুটো আলাদা প্রশ্ন, তাই দুটোই দেখানো হয়।
    """
    if len(baseline) != len(variant) or not baseline:
        return 0.0
    differences = np.asarray(variant, dtype=np.float64) - np.asarray(baseline, dtype=np.float64)
    spread = float(differences.std(ddof=1)) if differences.size > 1 else 0.0
    if spread == 0.0:
        # Every pair moved identically: either no change at all, or a
        # perfectly consistent one. Zero variance makes d undefined, so
        # report 0 for "no difference" and a large value otherwise.
        return 0.0 if float(differences.mean()) == 0.0 else 3.0
    return round(float(differences.mean()) / spread, 4)


def paired_permutation_test(
    baseline: list[float],
    variant: list[float],
    *,
    metric: str = "",
    permutations: int | None = None,
    alpha: float | None = None,
    seed: int | None = None,
    settings: Settings | None = None,
) -> SignificanceTest:
    """Two-sided paired permutation test on the difference of means.

    Procedure, exactly as implemented below:

    1. Compute the observed mean paired difference ``d_obs``.
    2. For each of N permutations, independently flip the sign of each
       pair's difference with probability one half. Sign flipping is
       equivalent to swapping which system that pair's two scores came
       from, which is precisely the null hypothesis.
    3. The p-value is the share of permutations where ``|d_perm| >= |d_obs|``.
    4. Add one to numerator and denominator. Without that correction the
       p-value can come out as exactly zero, which claims more certainty
       than N permutations can support.

    ধাপ ৪ গুরুত্বপূর্ণ: না করলে p-value একদম 0 আসতে পারে, যেটা N সংখ্যক
    permutation দিয়ে দাবি করা সম্ভব নয়।
    """
    s = settings or get_settings()
    permutations = permutations or s.eval_permutation_samples
    alpha = alpha or s.eval_significance_alpha
    seed = s.eval_random_seed if seed is None else seed

    n = min(len(baseline), len(variant))
    baseline_mean = round(float(np.mean(baseline)), 4) if baseline else 0.0
    variant_mean = round(float(np.mean(variant)), 4) if variant else 0.0

    if n < 2:
        return SignificanceTest(
            metric=metric,
            baseline_mean=baseline_mean,
            variant_mean=variant_mean,
            delta=round(variant_mean - baseline_mean, 4),
            p_value=1.0,
            is_significant=False,
            n_pairs=n,
            permutations=0,
            alpha=alpha,
        )

    base = np.asarray(baseline[:n], dtype=np.float64)
    var = np.asarray(variant[:n], dtype=np.float64)
    differences = var - base
    observed = float(differences.mean())

    if np.all(differences == 0):
        # Identical on every question. No test needed, and permuting zeros
        # would produce a meaningless p-value of 1.0 by construction.
        return SignificanceTest(
            metric=metric,
            baseline_mean=baseline_mean,
            variant_mean=variant_mean,
            delta=0.0,
            p_value=1.0,
            is_significant=False,
            n_pairs=n,
            permutations=0,
            alpha=alpha,
            effect_size=0.0,
        )

    rng = np.random.default_rng(seed)
    # Signs matrix of shape (permutations, n), each entry ±1.
    signs = rng.choice(np.array([-1.0, 1.0]), size=(permutations, n))
    permuted_means = (signs * differences).mean(axis=1)

    at_least_as_extreme = int(np.sum(np.abs(permuted_means) >= abs(observed)))
    p_value = (at_least_as_extreme + 1) / (permutations + 1)

    return SignificanceTest(
        metric=metric,
        baseline_mean=baseline_mean,
        variant_mean=variant_mean,
        delta=round(observed, 4),
        p_value=round(p_value, 5),
        is_significant=bool(p_value < alpha),
        n_pairs=n,
        permutations=permutations,
        alpha=alpha,
        effect_size=cohens_d_paired(baseline[:n], variant[:n]),
        minimum_detectable_effect=minimum_detectable_effect(baseline[:n], variant[:n], alpha=alpha),
        baseline_is_saturated=is_saturated(baseline[:n]),
    )


def compare_configurations(
    baseline_scores: dict[str, list[float]],
    variant_scores: dict[str, list[float]],
    *,
    metrics: tuple[str, ...] = ("recall_at_5", "mrr", "ndcg_at_5"),
    settings: Settings | None = None,
) -> list[SignificanceTest]:
    """Run the paired test for the headline metrics.

    Three metrics rather than all nine, deliberately. Each additional test
    raises the chance of one crossing alpha by luck alone — nine tests at
    alpha 0.05 give roughly a 37% chance of at least one false positive.
    Restricting to the three metrics that drive conclusions keeps that
    inflation small enough to live with, and the choice is declared rather
    than being a quiet side effect of what happened to be convenient.

    বেশি test করলে কোনো একটা দৈবক্রমেই significant আসবে। তাই মূল তিনটা
    metric-এই পরীক্ষা সীমিত রাখা হয়েছে, আর কারণটা এখানে লেখা।
    """
    s = settings or get_settings()
    if not s.eval_significance_test:
        return []

    results: list[SignificanceTest] = []
    for metric in metrics:
        baseline = baseline_scores.get(metric, [])
        variant = variant_scores.get(metric, [])
        if not baseline or not variant:
            continue
        results.append(paired_permutation_test(baseline, variant, metric=metric, settings=s))
    return results


def describe_interval(interval: ConfidenceInterval) -> str:
    """Render an interval for a terminal table or a report."""
    return f"{interval.mean:.3f} [{interval.lower:.3f}–{interval.upper:.3f}]"


def intervals_overlap(a: ConfidenceInterval, b: ConfidenceInterval) -> bool:
    """Do two confidence intervals overlap?

    A quick visual check, not a substitute for the permutation test:
    non-overlapping intervals imply a significant difference, but
    overlapping intervals do NOT imply the absence of one — paired data
    can show a reliable difference while both marginal intervals overlap,
    which is exactly why the paired test is run as well.

    interval মিলে গেলেও পার্থক্য সত্যি হতে পারে — তাই permutation test
    আলাদাভাবে চালানো হয়, শুধু interval দেখে সিদ্ধান্ত নেওয়া হয় না।
    """
    return not (a.upper < b.lower or b.upper < a.lower)


def minimum_detectable_effect(
    baseline: list[float],
    variant: list[float],
    *,
    alpha: float = 0.05,
    power: float = 0.80,
) -> float:
    """Smallest mean difference this sample size could reliably detect.

    Turns "not significant" into something actionable. "Not significant"
    alone is ambiguous — it conflates *no effect* with *not enough data* —
    and those call for opposite responses. This reports the second
    quantity directly:

        MDE = (z_{1-α/2} + z_{power}) · sd(differences) / √n

    So a result reading "hybrid improved MRR by +0.012, not significant,
    and this set could only have detected +0.043" says plainly that the
    experiment was underpowered rather than that the component is
    worthless. That distinction is the difference between a conclusion and
    a shrug.

    "significant নয়" কথাটা দুটো আলাদা জিনিস একসাথে বোঝায়: প্রভাব নেই,
    নাকি ডেটা কম। দুটোর সমাধান উল্টো। MDE দ্বিতীয়টা সরাসরি মেপে দেয় — এই
    সংখ্যার চেয়ে ছোট পার্থক্য এই প্রশ্নসেট ধরতেই পারবে না।

    Uses the normal approximation. At n≥30 that is close enough for a
    planning figure, and a planning figure is all this is for.
    """
    n = min(len(baseline), len(variant))
    if n < 2:
        return float("nan")

    differences = np.asarray(variant[:n], dtype=np.float64) - np.asarray(
        baseline[:n], dtype=np.float64
    )
    spread = float(differences.std(ddof=1))
    if spread == 0.0:
        # Every pair moved identically, so any nonzero mean difference is
        # detectable with certainty and a zero one never will be.
        return 0.0

    # Normal quantiles for the conventional α=0.05 (two-sided) and
    # power=0.80 (one-sided). Hardcoded rather than pulling in SciPy for
    # two constants.
    #
    # Non-conventional α or power values are NOT honoured — the figure
    # returned is always the one for 0.05/0.80 — so a caller passing
    # something else is warned rather than quietly given the wrong answer.
    # An earlier version used a conditional that returned the same number
    # on both branches, which looked like it supported other values and
    # did not.
    if abs(alpha - 0.05) > 1e-9 or abs(power - 0.80) > 1e-9:
        log.warning(
            "minimum_detectable_effect only implements α=0.05 / power=0.80; "
            "received α=%s / power=%s and is reporting the 0.05/0.80 figure. "
            "Use a statistics library if other values are needed.",
            alpha,
            power,
        )

    z_alpha = 1.959964  # two-sided 97.5th percentile of the standard normal
    z_power = 0.841621  # 80th percentile of the standard normal

    return round((z_alpha + z_power) * spread / math.sqrt(n), 4)


def is_saturated(scores: list[float], *, ceiling: float = 0.95) -> bool:
    """Is this metric so close to its maximum that nothing can improve it?

    A mean above the ceiling means almost every question is already
    answered perfectly, so there is no headroom for any configuration to
    demonstrate an advantage. Reported because a saturated benchmark
    produces a table of identical numbers, and the honest reading of that
    table is "this test set cannot discriminate" — not "these components
    are equivalent".

    metric যদি প্রায় সর্বোচ্চ মানে পৌঁছে যায়, তাহলে কোনো config উন্নতি
    দেখাতেই পারে না। তখন একই রকম সংখ্যার টেবিলের মানে "সব config সমান" নয়,
    বরং "এই প্রশ্নসেট পার্থক্য ধরতে পারছে না"।
    """
    if not scores:
        return False
    return float(np.mean(scores)) >= ceiling
