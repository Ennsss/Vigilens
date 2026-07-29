# backend/scripts/evaluate.py
"""Measure detection performance against a labeled video set.

The threshold that decides every incident VigiLens reports has never been
calibrated. This script is how that gets fixed: it scores a labeled set, sweeps
the threshold across the full score distribution, and reports what each
operating point actually costs.

Two stages, so the expensive one runs once:

    # 1. inference - slow, GPU-bound, writes scores to a cache
    python scripts/evaluate.py score --manifest data/eval.json --out results/scores.json

    # 2. metrics - instant, re-runnable, reads the cache
    python scripts/evaluate.py report --scores results/scores.json --out results/

Manifest format (JSON):

    {
      "name": "dcsass-shoplifting-holdout",
      "notes": "Held-out split; no clip here appears in training.",
      "clips": [
        {"path": "clips/normal_001.mp4", "label": 0},
        {"path": "clips/theft_014.mp4",  "label": 1}
      ]
    }

`path` is relative to the manifest's directory. `label` is 1 for clips
containing the target behaviour and 0 for clips that do not.

A clip's score is the maximum window score over every tracked person in it,
which mirrors deployment: one window crossing the threshold raises one
incident.

Nothing here invents numbers. Until you run it against a real labeled split,
the project's reported performance is unmeasured, and MODEL_CARD.md says so.
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from scripts import metrics  # noqa: E402

# cv2, torch and ultralytics are imported inside the functions that need them so
# that --help works on a machine without the CV stack installed.


def _load_models(threshold):
    """Import the detector lazily so --help works without weights present."""
    from vigilens_core.processing.anomaly_detector import AnomalyDetector
    from vigilens_core.processing.pose_estimator import PoseEstimator
    return PoseEstimator(), AnomalyDetector(threshold=threshold)


def score_clip(pose_estimator, detector, video_path, stride):
    """Return every window score for one clip.

    Returns:
        dict with 'max_score', 'window_count', 'track_count', and the raw
        'scores' list of {frame, track_id, score}.
    """
    import cv2

    pose_estimator.reset_tracker()
    detector.reset()

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"Could not open {video_path}")

    frame_number = 0
    rows = []
    tracks = set()

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            frame_number += 1
            if frame_number % stride != 0:
                continue

            _, tracked = pose_estimator.track(frame)
            if not tracked:
                continue

            for track_id, score in detector.observe_scores(tracked):
                tracks.add(track_id)
                rows.append({
                    'frame': frame_number,
                    'track_id': track_id,
                    'score': float(score),
                })
    finally:
        cap.release()

    return {
        'max_score': max((r['score'] for r in rows), default=None),
        'window_count': len(rows),
        'track_count': len(tracks),
        'frames_read': frame_number,
        'scores': rows,
    }


def cmd_score(args):
    manifest_path = os.path.abspath(args.manifest)
    with open(manifest_path) as f:
        manifest = json.load(f)

    base_dir = os.path.dirname(manifest_path)
    clips = manifest.get('clips', [])
    if not clips:
        raise SystemExit("Manifest contains no clips.")

    # Threshold is irrelevant during scoring - inf guarantees nothing fires and
    # no buffer is cleared, so every window is scored.
    pose_estimator, detector = _load_models(threshold=float('inf'))

    results = []
    skipped = []
    for i, clip in enumerate(clips, 1):
        clip_path = clip['path']
        if not os.path.isabs(clip_path):
            clip_path = os.path.join(base_dir, clip_path)

        if not os.path.exists(clip_path):
            print(f"[{i}/{len(clips)}] MISSING {clip_path}")
            skipped.append({'path': clip['path'], 'reason': 'file not found'})
            continue

        print(f"[{i}/{len(clips)}] {os.path.basename(clip_path)} "
              f"(label={clip['label']})", flush=True)
        try:
            scored = score_clip(pose_estimator, detector, clip_path, args.stride)
        except Exception as e:  # noqa: BLE001 - one bad clip must not lose the run
            print(f"    FAILED: {e}")
            skipped.append({'path': clip['path'], 'reason': str(e)})
            continue

        if scored['max_score'] is None:
            # No person was tracked for a full window. Not scoreable - and not
            # silently treated as normal, which would understate the miss rate.
            print(f"    no complete windows ({scored['frames_read']} frames read)")
            skipped.append({'path': clip['path'], 'reason': 'no complete pose windows'})
            continue

        print(f"    max_score={scored['max_score']:.6f} "
              f"windows={scored['window_count']} tracks={scored['track_count']}")

        results.append({
            'path': clip['path'],
            'label': int(clip['label']),
            **scored,
        })

    payload = {
        'manifest': manifest_path,
        'manifest_name': manifest.get('name'),
        'manifest_notes': manifest.get('notes'),
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'frame_stride': args.stride,
        'seg_len': detector.seg_len,
        'clips': results,
        'skipped': skipped,
    }

    os.makedirs(os.path.dirname(os.path.abspath(args.out)) or '.', exist_ok=True)
    with open(args.out, 'w') as f:
        json.dump(payload, f, indent=2)

    print(f"\nScored {len(results)} clips, skipped {len(skipped)}. "
          f"Wrote {args.out}")
    if skipped:
        print("Skipped clips are listed in the output; they are excluded from "
              "metrics rather than counted as normal.")


def cmd_report(args):
    with open(args.scores) as f:
        payload = json.load(f)

    clips = payload['clips']
    labels = [c['label'] for c in clips]
    scores = [c['max_score'] for c in clips]

    n_pos = sum(labels)
    n_neg = len(labels) - n_pos
    if n_pos == 0 or n_neg == 0:
        raise SystemExit(
            f"Need both classes to report metrics; got {n_pos} positive and "
            f"{n_neg} negative clips."
        )

    fpr, tpr, _ = metrics.roc_curve(labels, scores)
    precision, recall, _ = metrics.precision_recall_curve(labels, scores)
    roc_auc = metrics.auc(fpr, tpr)
    ap = metrics.average_precision(labels, scores)

    all_points = metrics.sweep(labels, scores)
    best_f1 = all_points[0]
    at_target_fpr = metrics.threshold_for_max_fpr(labels, scores, args.max_fpr)
    current = metrics.summarize_at(labels, scores, args.current_threshold)

    report = {
        'source': args.scores,
        'dataset': payload.get('manifest_name'),
        'dataset_notes': payload.get('manifest_notes'),
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'clip_counts': {'positive': n_pos, 'negative': n_neg,
                        'skipped': len(payload.get('skipped', []))},
        'roc_auc': roc_auc,
        'average_precision': ap,
        'operating_points': {
            'current_default': current,
            'max_f1': best_f1,
            f'max_fpr_{args.max_fpr}': at_target_fpr,
        },
        'full_sweep': all_points,
    }

    os.makedirs(args.out, exist_ok=True)
    report_path = os.path.join(args.out, 'metrics.json')
    with open(report_path, 'w') as f:
        json.dump(report, f, indent=2)

    _write_markdown(report, os.path.join(args.out, 'METRICS.md'))
    plotted = _plot(fpr, tpr, precision, recall, roc_auc, ap, args.out)

    print(f"ROC AUC          {roc_auc:.4f}")
    print(f"Average precision {ap:.4f}")
    print(f"Clips            {n_pos} positive / {n_neg} negative")
    print()
    print(f"Current default threshold {args.current_threshold}:")
    _print_point(current)
    print()
    print("Best-F1 threshold:")
    _print_point(best_f1)
    print()
    if at_target_fpr:
        print(f"Highest recall with FPR <= {args.max_fpr}:")
        _print_point(at_target_fpr)
    else:
        print(f"No threshold achieves FPR <= {args.max_fpr} on this set.")
    artifacts = 'metrics.json, METRICS.md and curves.png' if plotted \
        else 'metrics.json and METRICS.md (no plots: matplotlib missing)'
    print(f"\nWrote {artifacts} to {args.out}")


def _fmt(value):
    return 'n/a' if value is None else f'{value:.4f}'


def _print_point(point):
    print(f"  threshold={point['threshold']:.6f}  "
          f"precision={_fmt(point['precision'])}  "
          f"recall={_fmt(point['recall'])}  "
          f"FPR={_fmt(point['false_positive_rate'])}  "
          f"F1={_fmt(point['f1'])}")
    print(f"  tp={point['tp']} fp={point['fp']} fn={point['fn']} tn={point['tn']}")


def _write_markdown(report, path):
    """Emit a table that can be pasted into the README verbatim."""
    counts = report['clip_counts']
    lines = [
        "# Measured detection performance",
        "",
        f"- Dataset: **{report['dataset'] or 'unnamed'}**",
        f"- Clips: {counts['positive']} positive, {counts['negative']} negative"
        + (f", {counts['skipped']} skipped" if counts['skipped'] else ""),
        f"- ROC AUC: **{report['roc_auc']:.4f}**",
        f"- Average precision: **{report['average_precision']:.4f}**",
        f"- Generated: {report['generated_at']}",
        "",
    ]
    if report.get('dataset_notes'):
        lines += [f"> {report['dataset_notes']}", ""]

    lines += [
        "| Operating point | Threshold | Precision | Recall | FPR | F1 | TP | FP | FN | TN |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for name, point in report['operating_points'].items():
        if point is None:
            lines.append(f"| {name} | not achievable | - | - | - | - | - | - | - | - |")
            continue
        lines.append(
            f"| {name} | {point['threshold']:.6f} | {_fmt(point['precision'])} | "
            f"{_fmt(point['recall'])} | {_fmt(point['false_positive_rate'])} | "
            f"{_fmt(point['f1'])} | {point['tp']} | {point['fp']} | "
            f"{point['fn']} | {point['tn']} |"
        )

    lines += [
        "",
        "Clip score is the maximum window score across all tracked people, "
        "matching deployment: one window over threshold raises one incident.",
        "",
    ]
    with open(path, 'w') as f:
        f.write("\n".join(lines))


def _plot(fpr, tpr, precision, recall, roc_auc, ap, out_dir):
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed; skipping plots.")
        return False

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.5))

    ax1.plot(fpr, tpr, lw=2, label=f'ROC (AUC = {roc_auc:.3f})')
    ax1.plot([0, 1], [0, 1], '--', lw=1, color='grey', label='chance')
    ax1.set_xlabel('False positive rate')
    ax1.set_ylabel('True positive rate')
    ax1.set_title('ROC')
    ax1.legend(loc='lower right')
    ax1.grid(alpha=0.3)

    ax2.plot(recall, precision, lw=2, label=f'PR (AP = {ap:.3f})')
    ax2.set_xlabel('Recall')
    ax2.set_ylabel('Precision')
    ax2.set_title('Precision-Recall')
    ax2.set_ylim(0, 1.02)
    ax2.legend(loc='lower left')
    ax2.grid(alpha=0.3)

    fig.tight_layout()
    path = os.path.join(out_dir, 'curves.png')
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"Wrote {path}")
    return True


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest='command', required=True)

    p_score = sub.add_parser('score', help='Run inference over a labeled manifest.')
    p_score.add_argument('--manifest', required=True, help='Path to the JSON manifest.')
    p_score.add_argument('--out', default='results/scores.json',
                         help='Where to write the score cache.')
    p_score.add_argument('--stride', type=int, default=None,
                         help='Frame stride. Defaults to Config.FRAME_STRIDE so '
                              'evaluation matches production.')
    p_score.set_defaults(func=cmd_score)

    p_report = sub.add_parser('report', help='Compute metrics from a score cache.')
    p_report.add_argument('--scores', default='results/scores.json')
    p_report.add_argument('--out', default='results/')
    p_report.add_argument('--current-threshold', type=float, default=None,
                          help='Threshold to report alongside the sweep. '
                               'Defaults to Config.ANOMALY_THRESHOLD.')
    p_report.add_argument('--max-fpr', type=float, default=0.05,
                          help='Target false-positive rate for operating-point '
                               'selection (default 0.05).')
    p_report.set_defaults(func=cmd_report)

    args = parser.parse_args()

    # Defaults come from the app config so the harness cannot drift from what
    # actually runs in production.
    from config import Config
    if getattr(args, 'stride', None) is None and args.command == 'score':
        args.stride = Config.FRAME_STRIDE
    if getattr(args, 'current_threshold', None) is None and args.command == 'report':
        args.current_threshold = Config.ANOMALY_THRESHOLD

    args.func(args)


if __name__ == '__main__':
    main()
