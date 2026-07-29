# backend/tests/test_metrics.py
"""Threshold-sweep metrics.

These are the numbers the project will publish, so they are checked against
cases with known answers rather than against themselves.
"""
import numpy as np
import pytest

from scripts import metrics


def test_perfectly_separable_scores():
    labels = [0, 0, 0, 0, 1, 1, 1, 1]
    scores = [0.1, 0.2, 0.3, 0.4, 0.6, 0.7, 0.8, 0.9]

    fpr, tpr, _ = metrics.roc_curve(labels, scores)
    assert metrics.auc(fpr, tpr) == pytest.approx(1.0)
    assert metrics.average_precision(labels, scores) == pytest.approx(1.0)


def test_all_scores_tied_is_chance():
    """A detector with no signal must report 0.5, not something flattering."""
    labels = [0, 1, 0, 1, 0, 1, 0, 1]
    scores = [0.5] * 8

    fpr, tpr, _ = metrics.roc_curve(labels, scores)
    assert metrics.auc(fpr, tpr) == pytest.approx(0.5)


def test_perfectly_inverted_scores():
    labels = [0, 0, 1, 1]
    scores = [0.9, 0.8, 0.2, 0.1]

    fpr, tpr, _ = metrics.roc_curve(labels, scores)
    assert metrics.auc(fpr, tpr) == pytest.approx(0.0)


def test_roc_requires_both_classes():
    with pytest.raises(ValueError, match='both classes'):
        metrics.roc_curve([1, 1, 1], [0.1, 0.2, 0.3])
    with pytest.raises(ValueError, match='both classes'):
        metrics.roc_curve([0, 0, 0], [0.1, 0.2, 0.3])


def test_precision_recall_requires_a_positive():
    with pytest.raises(ValueError, match='positive'):
        metrics.precision_recall_curve([0, 0], [0.1, 0.2])


def test_roc_curve_starts_at_origin():
    fpr, tpr, thresholds = metrics.roc_curve([0, 1], [0.1, 0.9])
    assert fpr[0] == 0.0
    assert tpr[0] == 0.0
    assert thresholds[0] == np.inf


def test_confusion_uses_strictly_greater_than():
    """Must match AnomalyDetector.observe(), which uses score > threshold.

    A >= comparison here would shift every reported operating point relative to
    what production actually does.
    """
    counts = metrics.confusion_at(labels=[1, 0], scores=[0.5, 0.5], threshold=0.5)
    assert counts == {'tp': 0, 'fp': 0, 'fn': 1, 'tn': 1}


def test_summarize_at_computes_known_values():
    labels = [1, 1, 1, 0, 0, 0, 0]
    scores = [0.9, 0.8, 0.2, 0.7, 0.1, 0.1, 0.1]

    point = metrics.summarize_at(labels, scores, 0.5)
    # Above 0.5: two positives (0.9, 0.8) and one negative (0.7).
    assert point['tp'] == 2
    assert point['fp'] == 1
    assert point['fn'] == 1
    assert point['tn'] == 3
    assert point['precision'] == pytest.approx(2 / 3)
    assert point['recall'] == pytest.approx(2 / 3)
    assert point['false_positive_rate'] == pytest.approx(1 / 4)
    assert point['f1'] == pytest.approx(2 / 3)


def test_summarize_reports_none_not_zero_for_undefined_precision():
    """Nothing predicted positive: precision is undefined, not 0."""
    point = metrics.summarize_at([1, 0], [0.1, 0.1], threshold=0.9)
    assert point['precision'] is None
    assert point['f1'] is None


def test_sweep_orders_by_f1():
    labels = [0, 0, 1, 1]
    scores = [0.1, 0.2, 0.8, 0.9]

    rows = metrics.sweep(labels, scores)
    assert rows[0]['f1'] == pytest.approx(1.0)
    f1s = [r['f1'] for r in rows if r['f1'] is not None]
    assert f1s == sorted(f1s, reverse=True)


def test_threshold_for_max_fpr_respects_the_constraint():
    labels = [0, 0, 0, 0, 1, 1, 1, 1]
    scores = [0.1, 0.2, 0.3, 0.75, 0.6, 0.7, 0.8, 0.9]

    point = metrics.threshold_for_max_fpr(labels, scores, max_fpr=0.0)
    assert point['false_positive_rate'] == pytest.approx(0.0)
    # 0.75 is a negative, so a zero-FPR threshold must sit above it and can
    # only recover the two positives scoring higher.
    assert point['recall'] == pytest.approx(0.5)

    relaxed = metrics.threshold_for_max_fpr(labels, scores, max_fpr=0.25)
    assert relaxed['recall'] == pytest.approx(1.0)


def test_zero_fpr_can_only_be_met_by_never_firing():
    """The degenerate operating point is reported, not hidden.

    Here the single negative outscores the single positive, so the only way to
    reach FPR 0 is a threshold that fires at nothing. Returning that - rather
    than a flattering point - is what stops a useless configuration from
    looking like a safe one.
    """
    labels = [0, 1]
    scores = [0.9, 0.1]

    point = metrics.threshold_for_max_fpr(labels, scores, max_fpr=0.0)
    assert point is not None
    assert point['false_positive_rate'] == pytest.approx(0.0)
    assert point['recall'] == pytest.approx(0.0)
    assert point['tp'] == 0


def test_min_recall_rejects_the_degenerate_point():
    labels = [0, 1]
    scores = [0.9, 0.1]
    assert metrics.threshold_for_max_fpr(
        labels, scores, max_fpr=0.0, min_recall=0.5
    ) is None


def test_min_recall_still_accepts_a_usable_point():
    labels = [0, 0, 1, 1]
    scores = [0.1, 0.2, 0.8, 0.9]
    point = metrics.threshold_for_max_fpr(
        labels, scores, max_fpr=0.0, min_recall=0.9
    )
    assert point is not None
    assert point['recall'] == pytest.approx(1.0)


def test_average_precision_matches_hand_calculation():
    labels = [1, 0, 1]
    scores = [0.9, 0.6, 0.3]
    # Ranked: hit (P=1.0, recall 0.5), miss, hit (P=2/3, recall 1.0).
    expected = 0.5 * 1.0 + 0.5 * (2 / 3)
    assert metrics.average_precision(labels, scores) == pytest.approx(expected)
