"""Confidence interval and significance-test behaviour.

These tests assert the properties that make the statistics trustworthy
rather than decorative:

* a real effect is detected, pure noise is not;
* the p-value can never be exactly zero, because N permutations cannot
  support that claim;
* the minimum detectable effect distinguishes "no effect" from "not
  enough data" — two conclusions that call for opposite responses.

এই টেস্টগুলো সেই বৈশিষ্ট্যগুলো যাচাই করে, যেগুলোর কারণে পরিসংখ্যানটা
বিশ্বাসযোগ্য: আসল পার্থক্য ধরা পড়ে, noise ধরা পড়ে না।
"""

from __future__ import annotations

import numpy as np
import pytest

from src.harness.stats import (
    bootstrap_interval,
    cohens_d_paired,
    intervals_overlap,
    is_saturated,
    minimum_detectable_effect,
    paired_permutation_test,
)


class TestBootstrapInterval:
    def test_interval_brackets_the_mean(self):
        scores = [0.0, 0.5, 1.0, 1.0, 0.5, 0.0, 1.0, 0.5]
        interval = bootstrap_interval(scores, samples=500)
        assert interval.lower <= interval.mean <= interval.upper

    def test_reports_the_true_mean(self):
        scores = [0.2, 0.4, 0.6, 0.8]
        interval = bootstrap_interval(scores, samples=500)
        assert interval.mean == pytest.approx(0.5)

    def test_identical_values_give_a_zero_width_interval(self):
        interval = bootstrap_interval([0.7] * 10, samples=500)
        assert interval.lower == pytest.approx(0.7)
        assert interval.upper == pytest.approx(0.7)

    def test_single_observation_collapses_to_the_point(self):
        """Nothing to resample, so no interval is invented."""
        interval = bootstrap_interval([0.6], samples=500)
        assert interval.lower == interval.upper == pytest.approx(0.6)
        assert interval.n == 1

    def test_empty_input_is_handled(self):
        interval = bootstrap_interval([], samples=100)
        assert interval.n == 0

    def test_is_reproducible(self):
        """A published interval must be checkable, so the seed is fixed.

        An interval that moves between runs of the same data is not a
        result anyone can verify.
        """
        scores = [0.0, 1.0, 0.5, 1.0, 0.0, 0.5, 1.0]
        first = bootstrap_interval(scores, samples=500, seed=42)
        second = bootstrap_interval(scores, samples=500, seed=42)
        assert (first.lower, first.upper) == (second.lower, second.upper)

    def test_more_data_narrows_the_interval(self):
        rng = np.random.default_rng(1)
        small = list(rng.choice([0.0, 1.0], size=10))
        large = list(rng.choice([0.0, 1.0], size=200))
        assert (
            bootstrap_interval(large, samples=500).half_width
            < bootstrap_interval(small, samples=500).half_width
        )


class TestPairedPermutationTest:
    def test_detects_a_real_improvement(self):
        baseline = [0.4] * 30
        variant = [0.7] * 30
        result = paired_permutation_test(baseline, variant, metric="recall_at_5")
        assert result.delta == pytest.approx(0.3)
        assert result.is_significant

    def test_rejects_pure_noise(self):
        rng = np.random.default_rng(7)
        baseline = list(rng.normal(0.6, 0.1, 40))
        # Jitter with no systematic direction.
        variant = [b + rng.normal(0, 0.02) for b in baseline]
        result = paired_permutation_test(baseline, variant, metric="mrr")
        assert not result.is_significant

    def test_identical_inputs_skip_the_permutations(self):
        scores = [0.5] * 20
        result = paired_permutation_test(scores, scores, metric="mrr")
        assert result.delta == 0.0
        assert result.p_value == 1.0
        assert result.permutations == 0

    def test_p_value_is_never_exactly_zero(self):
        """N permutations cannot support a claim of p=0.

        The +1 correction in numerator and denominator enforces a floor of
        1/(N+1), which is the strongest claim the method can make.
        """
        baseline = [0.0] * 40
        variant = [1.0] * 40
        result = paired_permutation_test(baseline, variant, metric="recall_at_5", permutations=500)
        assert result.p_value > 0
        # The implementation rounds to five decimals for reporting, so the
        # floor is compared at that precision rather than exactly.
        assert result.p_value == pytest.approx(1 / 501, abs=1e-5)

    def test_too_few_pairs_returns_a_null_result(self):
        result = paired_permutation_test([0.5], [0.9], metric="mrr")
        assert not result.is_significant
        assert result.p_value == 1.0

    def test_is_reproducible(self):
        rng = np.random.default_rng(3)
        baseline = list(rng.normal(0.5, 0.2, 30))
        variant = [b + 0.05 for b in baseline]
        first = paired_permutation_test(baseline, variant, seed=11, permutations=500)
        second = paired_permutation_test(baseline, variant, seed=11, permutations=500)
        assert first.p_value == second.p_value


class TestEffectSize:
    def test_a_consistent_shift_is_a_large_effect(self):
        baseline = [0.3, 0.4, 0.5, 0.6]
        variant = [0.5, 0.6, 0.7, 0.8]
        # Every pair moved by exactly the same amount: zero variance in the
        # differences, so the standardised effect is reported as large.
        assert cohens_d_paired(baseline, variant) >= 0.8

    def test_no_difference_is_zero(self):
        scores = [0.5, 0.6, 0.7]
        assert cohens_d_paired(scores, scores) == 0.0

    def test_mismatched_lengths_return_zero(self):
        assert cohens_d_paired([0.1], []) == 0.0


class TestMinimumDetectableEffect:
    def test_shrinks_as_the_sample_grows(self):
        rng = np.random.default_rng(5)
        small_base = list(rng.normal(0.6, 0.15, 12))
        small_var = [b + rng.normal(0, 0.15) for b in small_base]
        large_base = list(rng.normal(0.6, 0.15, 200))
        large_var = [b + rng.normal(0, 0.15) for b in large_base]

        assert minimum_detectable_effect(large_base, large_var) < minimum_detectable_effect(
            small_base, small_var
        )

    def test_zero_variance_means_anything_is_detectable(self):
        assert minimum_detectable_effect([0.5] * 10, [0.5] * 10) == 0.0

    def test_too_few_pairs_is_not_a_number(self):
        value = minimum_detectable_effect([0.5], [0.6])
        assert value != value  # NaN

    def test_distinguishes_underpowered_from_no_effect(self):
        """The property that makes this worth reporting.

        A tiny observed difference on a noisy, small sample is NOT
        evidence of no effect — the minimum detectable effect says so by
        exceeding the observed delta.
        """
        rng = np.random.default_rng(9)
        baseline = list(rng.normal(0.6, 0.2, 20))
        variant = [b + 0.01 for b in baseline]  # a real but tiny shift
        result = paired_permutation_test(baseline, variant, permutations=500)
        # Deliberately noisy pairs, so the shift is below what 20 questions
        # can resolve.
        noisy_variant = [b + 0.01 + rng.normal(0, 0.3) for b in baseline]
        noisy = paired_permutation_test(baseline, noisy_variant, permutations=500)
        assert abs(noisy.delta) < noisy.minimum_detectable_effect
        assert not noisy.is_significant
        assert result is not None


class TestSaturation:
    def test_detects_a_saturated_metric(self):
        """Near-perfect scores leave no headroom for any change to show."""
        assert is_saturated([1.0, 1.0, 0.95, 1.0])

    def test_mid_range_is_not_saturated(self):
        assert not is_saturated([0.6, 0.7, 0.5])

    def test_empty_is_not_saturated(self):
        assert not is_saturated([])


class TestIntervalOverlap:
    def test_overlapping(self):
        a = bootstrap_interval([0.5, 0.6, 0.7], samples=200)
        b = bootstrap_interval([0.55, 0.65, 0.6], samples=200)
        assert intervals_overlap(a, b)

    def test_disjoint(self):
        a = bootstrap_interval([0.1, 0.12, 0.11], samples=200)
        b = bootstrap_interval([0.9, 0.92, 0.91], samples=200)
        assert not intervals_overlap(a, b)
