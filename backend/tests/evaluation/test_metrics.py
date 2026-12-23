"""Retrieval metric tests, against values computed by hand.

If a metric implementation is wrong, every number this project publishes
is wrong — including the ones in the README. So these tests use examples
small enough to verify on paper, and assert the exact expected value
rather than a range.

``test_ndcg_matches_closed_form`` is the one that matters most: it checks
nDCG against ``1/log2(3)`` to nine significant figures. An nDCG that is
merely "about right" would shift every ranking comparison in the ablation.

metric ভুল হলে README-র প্রতিটা সংখ্যাই ভুল। তাই এমন ছোট উদাহরণ ব্যবহার করা
হয়েছে, যেগুলোর উত্তর কাগজে-কলমে মিলিয়ে দেখা যায়।
"""

from __future__ import annotations

import math

import pytest

from src.harness.metrics import (
    aggregate_retrieval,
    diagnose,
    first_relevant_rank,
    hit,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)


class TestRecallAtK:
    def test_all_relevant_found(self):
        assert recall_at_k(["a", "b", "c"], {"a", "b"}, 3) == 1.0

    def test_half_found(self):
        # relevant = {a, b}; top 3 contains only a → 1/2
        assert recall_at_k(["a", "x", "y"], {"a", "b"}, 3) == 0.5

    def test_cutoff_hides_a_later_hit(self):
        """The relevant item at rank 3 is invisible to recall@2."""
        assert recall_at_k(["x", "y", "a"], {"a"}, 2) == 0.0
        assert recall_at_k(["x", "y", "a"], {"a"}, 3) == 1.0

    def test_empty_relevant_set_returns_zero_not_error(self):
        """Must not raise: evaluation code that throws becomes a silent zero."""
        assert recall_at_k(["a"], set(), 5) == 0.0

    def test_k_of_zero_is_defined(self):
        assert recall_at_k(["a"], {"a"}, 0) == 0.0


class TestPrecisionAtK:
    def test_all_relevant(self):
        assert precision_at_k(["a", "b"], {"a", "b"}, 2) == 1.0

    def test_one_of_four(self):
        assert precision_at_k(["a", "x", "y", "z"], {"a"}, 4) == 0.25

    def test_denominator_is_results_returned_not_k(self):
        """Two results retrieved with k=5 → denominator 2, not 5.

        Dividing by k would penalise the retriever for results it never
        claimed to have.
        """
        assert precision_at_k(["a", "x"], {"a"}, 5) == 0.5

    def test_empty_results(self):
        assert precision_at_k([], {"a"}, 5) == 0.0


class TestReciprocalRank:
    @pytest.mark.parametrize(
        ("retrieved", "expected"),
        [
            (["a", "x"], 1.0),
            (["x", "a"], 0.5),
            (["x", "y", "a"], 1 / 3),
            (["x", "y", "z", "w", "a"], 0.2),
            (["x", "y"], 0.0),
        ],
    )
    def test_reciprocal_of_first_hit_rank(self, retrieved, expected):
        assert reciprocal_rank(retrieved, {"a"}) == pytest.approx(expected)


class TestFirstRelevantRank:
    def test_reports_the_rank(self):
        assert first_relevant_rank(["x", "y", "a"], {"a"}) == 3

    def test_none_when_never_retrieved(self):
        """``None`` and ``0`` must not be confused: one means 'not found',
        the other would read as 'found at rank 0', which does not exist."""
        assert first_relevant_rank(["x", "y"], {"a"}) is None


class TestNDCG:
    def test_perfect_ranking_is_one(self):
        assert ndcg_at_k(["a", "b"], {"a", "b"}, 2) == 1.0

    def test_ndcg_matches_closed_form(self):
        """One relevant item at rank 2, k=2.

        DCG  = 1 / log2(2 + 1) = 1 / log2(3)
        IDCG = 1 / log2(1 + 1) = 1
        nDCG = 1 / log2(3) ≈ 0.6309297535
        """
        got = ndcg_at_k(["x", "a"], {"a"}, 2)
        assert got == pytest.approx(1 / math.log2(3), rel=1e-9)

    def test_nothing_relevant_is_zero(self):
        assert ndcg_at_k(["x", "y"], {"a"}, 2) == 0.0

    def test_ndcg_rewards_order_where_recall_is_blind(self):
        """The whole reason nDCG is reported alongside recall.

        Both orderings retrieve the one relevant item within the top 3, so
        recall cannot tell them apart. nDCG can, and the difference matters
        because a model weights earlier context more heavily.
        """
        good_order = ["a", "x", "y"]
        bad_order = ["x", "y", "a"]
        relevant = {"a"}

        assert recall_at_k(good_order, relevant, 3) == recall_at_k(bad_order, relevant, 3)
        assert ndcg_at_k(good_order, relevant, 3) > ndcg_at_k(bad_order, relevant, 3)

    def test_ideal_dcg_is_capped_at_k(self):
        """With three relevant items and k=2, the best achievable is two hits.

        Not capping would divide by an unreachable ideal and understate
        every score.
        """
        assert ndcg_at_k(["a", "b"], {"a", "b", "c"}, 2) == 1.0


class TestHit:
    def test_any_hit_counts(self):
        assert hit(["x", "a"], {"a"}) == 1.0

    def test_no_hit(self):
        assert hit(["x", "y"], {"a"}) == 0.0


class TestAggregation:
    def test_unlabelled_questions_are_excluded_not_scored_zero(self):
        """Abstention tests have no retrieval ground truth by design.

        Counting them as zero-recall would make a correctly-abstaining
        system look like a broken retriever — the opposite of the truth.
        """
        pairs = [
            (["a"], {"a"}),  # perfect
            (["x"], set()),  # an abstention test: no labels
        ]
        metrics = aggregate_retrieval(pairs)
        assert metrics.recall_at_5 == 1.0
        assert metrics.mrr == 1.0

    def test_all_unlabelled_returns_zeroed_metrics(self):
        metrics = aggregate_retrieval([(["x"], set())])
        assert metrics.recall_at_5 == 0.0

    def test_mean_across_questions(self):
        pairs = [(["a"], {"a"}), (["x", "a"], {"a"})]
        metrics = aggregate_retrieval(pairs)
        # MRR = mean(1.0, 0.5) = 0.75
        assert metrics.mrr == pytest.approx(0.75)


class TestDiagnosis:
    def test_never_retrieved(self):
        text = diagnose(["x", "y"], {"a"}, final_top_k=5)
        assert "never retrieved" in text

    def test_outside_the_context_window(self):
        retrieved = [f"x{i}" for i in range(8)] + ["a"]
        text = diagnose(retrieved, {"a"}, final_top_k=5)
        assert "outside the top 5" in text

    def test_rank_one(self):
        assert "rank 1" in diagnose(["a"], {"a"}, final_top_k=5)

    def test_correct_abstention(self):
        text = diagnose([], set(), final_top_k=5, abstained=True, is_answerable=False)
        assert "correct abstention" in text

    def test_failure_to_abstain(self):
        text = diagnose([], set(), final_top_k=5, abstained=False, is_answerable=False)
        assert "FAILED to abstain" in text

    def test_abstained_despite_a_perfect_hit(self):
        text = diagnose(["a"], {"a"}, final_top_k=5, abstained=True)
        assert "relevance floor" in text
