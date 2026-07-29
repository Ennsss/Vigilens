# backend/scripts/metrics.py
"""Threshold-sweep metrics, implemented directly on numpy.

Deliberately dependency-free (no scikit-learn) so that reproducing the reported
numbers needs nothing beyond what the project already installs.

Convention throughout: `scores` are anomaly scores where higher means more
anomalous, and `labels` are 1 for anomalous and 0 for normal.
"""
import numpy as np

# np.trapz was renamed np.trapezoid in numpy 2.0.
_trapezoid = getattr(np, 'trapezoid', None) or np.trapz


def roc_curve(labels, scores):
    """Return (fpr, tpr, thresholds), each ordered by descending threshold.

    Includes the degenerate all-negative operating point at the start so the
    curve begins at (0, 0).
    """
    labels = np.asarray(labels, dtype=int)
    scores = np.asarray(scores, dtype=float)

    order = np.argsort(-scores, kind='mergesort')
    scores = scores[order]
    labels = labels[order]

    positives = labels.sum()
    negatives = len(labels) - positives
    if positives == 0 or negatives == 0:
        raise ValueError(
            "ROC needs both classes present; got "
            f"{positives} positive and {negatives} negative examples."
        )

    tp = np.cumsum(labels)
    fp = np.cumsum(1 - labels)

    # Collapse ties: only keep the last index of each run of equal scores,
    # otherwise tied examples produce spurious intermediate points.
    distinct = np.where(np.diff(scores))[0]
    keep = np.r_[distinct, len(scores) - 1]

    tpr = np.r_[0.0, tp[keep] / positives]
    fpr = np.r_[0.0, fp[keep] / negatives]
    thresholds = np.r_[np.inf, scores[keep]]
    return fpr, tpr, thresholds


def precision_recall_curve(labels, scores):
    """Return (precision, recall, thresholds), ordered by descending threshold."""
    labels = np.asarray(labels, dtype=int)
    scores = np.asarray(scores, dtype=float)

    order = np.argsort(-scores, kind='mergesort')
    scores = scores[order]
    labels = labels[order]

    positives = labels.sum()
    if positives == 0:
        raise ValueError("Precision/recall needs at least one positive example.")

    tp = np.cumsum(labels)
    fp = np.cumsum(1 - labels)

    distinct = np.where(np.diff(scores))[0]
    keep = np.r_[distinct, len(scores) - 1]

    precision = tp[keep] / (tp[keep] + fp[keep])
    recall = tp[keep] / positives
    return precision, recall, scores[keep]


def auc(x, y):
    """Trapezoidal area under a curve whose x is monotonically non-decreasing."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    order = np.argsort(x, kind='mergesort')
    return float(_trapezoid(y[order], x[order]))


def average_precision(labels, scores):
    """Step-wise average precision: sum over recall increments."""
    precision, recall, _ = precision_recall_curve(labels, scores)
    recall_prev = np.r_[0.0, recall[:-1]]
    return float(np.sum((recall - recall_prev) * precision))


def confusion_at(labels, scores, threshold):
    """Counts for a fixed threshold, using score > threshold as positive.

    The comparison matches AnomalyDetector.observe() exactly - strictly greater,
    not >= - so a threshold chosen here behaves identically in production.
    """
    labels = np.asarray(labels, dtype=int)
    predicted = np.asarray(scores, dtype=float) > threshold

    tp = int(np.sum((predicted == 1) & (labels == 1)))
    fp = int(np.sum((predicted == 1) & (labels == 0)))
    fn = int(np.sum((predicted == 0) & (labels == 1)))
    tn = int(np.sum((predicted == 0) & (labels == 0)))
    return {'tp': tp, 'fp': fp, 'fn': fn, 'tn': tn}


def summarize_at(labels, scores, threshold):
    """Full operating-point summary at one threshold."""
    counts = confusion_at(labels, scores, threshold)
    tp, fp, fn, tn = counts['tp'], counts['fp'], counts['fn'], counts['tn']

    def ratio(num, den):
        return (num / den) if den else None

    precision = ratio(tp, tp + fp)
    recall = ratio(tp, tp + fn)
    f1 = None
    if precision is not None and recall is not None and (precision + recall) > 0:
        f1 = 2 * precision * recall / (precision + recall)

    return {
        'threshold': float(threshold),
        **counts,
        'precision': precision,
        'recall': recall,
        'specificity': ratio(tn, tn + fp),
        'false_positive_rate': ratio(fp, fp + tn),
        'f1': f1,
    }


def sweep(labels, scores, candidates=None):
    """Summarize every candidate threshold, best F1 first."""
    if candidates is None:
        candidates = np.unique(np.asarray(scores, dtype=float))
    rows = [summarize_at(labels, scores, t) for t in candidates]
    return sorted(rows, key=lambda r: (r['f1'] is not None, r['f1']), reverse=True)


def threshold_for_max_fpr(labels, scores, max_fpr, min_recall=0.0):
    """Highest-recall threshold whose false-positive rate stays within max_fpr.

    This is usually the right way to choose an operating point for a
    surveillance tool: every false positive costs an operator a review of an
    innocent person, so the tolerable rate is a policy decision, not something
    to be read off an F1 maximum.

    Note the degenerate solution. A threshold above every score fires at nothing,
    so it trivially satisfies any FPR target at zero recall. That point is
    returned when it is genuinely the best available, because "you can only hit
    this FPR by never firing" is the honest answer - but pass min_recall to
    reject it and get None instead.

    Returns None if no candidate threshold satisfies both constraints.
    """
    best = None
    for row in sweep(labels, scores):
        fpr = row['false_positive_rate']
        recall = row['recall'] or 0.0
        if fpr is None or fpr > max_fpr or recall < min_recall:
            continue
        if best is None or recall > (best['recall'] or 0.0):
            best = row
    return best
