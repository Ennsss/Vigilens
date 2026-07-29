# Evaluating the detector

## What the number 0.015 was

Until recently the entire decision boundary of VigiLens was one line:

```python
ANOMALY_THRESHOLD = 0.015
```

Every incident the system had ever reported traced back to that constant, and
nothing in the repository derived it, validated it, or recorded what it cost.
It is now `Config.ANOMALY_THRESHOLD` (overridable via the `ANOMALY_THRESHOLD`
environment variable), but **it is still uncalibrated**. Choosing it properly is
what this document is for.

## What the model actually outputs

A GCAE tokenizes a window of `SEG_LEN` (12) skeleton frames and a transformer
reconstructs those tokens. The score is mean squared reconstruction error, so it
measures **how unlike the training distribution a pose sequence is**. That is a
novelty score. It is not a theft classifier, and the gap between the two is
exactly what has to be measured rather than assumed.

Windows are built per tracked person. A window spans `SEG_LEN * FRAME_STRIDE`
= 12 x 3 = 36 source frames, identically in the live and upload paths.

## Building a labeled set

You need clips labeled for the target behaviour, with **no overlap with
training data**. Options:

- **DCSASS Dataset** — clip-level labels per category, including Shoplifting.
  Closest fit to this manifest format.
- **UCF-Crime** — 1,900 long untrimmed videos, video-level labels, with a
  frame-annotated test split.
- **Your own footage** — legitimate, and often the only honest option, but it
  must be captured with consent and a documented retention policy. See
  `MODEL_CARD.md`.

Write a manifest:

```json
{
  "name": "dcsass-shoplifting-holdout",
  "notes": "Held-out split. No clip appears in transformer_shoplifting.ipynb training.",
  "clips": [
    {"path": "clips/normal_001.mp4", "label": 0},
    {"path": "clips/theft_014.mp4",  "label": 1}
  ]
}
```

`path` is relative to the manifest file. `label` is 1 for clips containing the
behaviour, 0 otherwise. Both classes must be present.

Keep the positive/negative ratio near what the deployment actually sees. On a
balanced set precision looks far better than it will in a shop where the base
rate of theft per person-window is tiny — this is the single most common way a
surveillance model's reported precision misleads.

## Running it

Two stages, so inference runs once:

```bash
cd backend

# 1. Score every window. Slow; GPU strongly preferred.
python scripts/evaluate.py score \
    --manifest ../data/eval.json \
    --out results/scores.json

# 2. Compute metrics. Instant, and re-runnable as often as you like.
python scripts/evaluate.py report \
    --scores results/scores.json \
    --out results/ \
    --max-fpr 0.05
```

Stage 2 writes:

- `results/metrics.json` — full threshold sweep
- `results/METRICS.md` — a table to paste into the README
- `results/curves.png` — ROC and precision-recall curves

A clip's score is the **maximum** window score over all tracked people in it,
which mirrors deployment: one window over threshold raises one incident.

Clips where no person was tracked for a full window are **skipped and listed**,
not scored as normal. Counting them as normal would understate the miss rate.

## Choosing the operating point

The harness reports three:

| Point | Meaning |
|---|---|
| `current_default` | What `Config.ANOMALY_THRESHOLD` gives you today |
| `max_f1` | Best F1 over the sweep |
| `max_fpr_0.05` | Highest recall while keeping FPR at or below the target |

**Prefer the FPR-constrained point.** F1 treats a false positive and a missed
event as symmetric costs. Here they are not: a false positive means an operator
reviews footage of an innocent person, and at scale that is the dominant harm
the system produces. Pick the false-positive rate you are willing to defend,
then take the best recall available at that rate.

Convert it to a rate operators will feel. At FPR *f*, with *n* person-windows
per hour per camera, expect approximately `f x n` false alerts per camera-hour.
Put **that** number in the README, not just a ratio.

Then set it and record it:

```bash
export ANOMALY_THRESHOLD=0.0231
```

## Measuring the deployed rate

Offline metrics come from one dataset and drift once real cameras are involved,
so review verdicts are recorded in the database:

```
POST /api/incidents/<id>/review   {"outcome": "confirmed" | "false_positive" | "inconclusive"}
GET  /api/incidents/review-stats
```

`review-stats` returns precision and false-positive rate over adjudicated
incidents only. When nothing has been adjudicated it returns `null` rather than
zero — an unmeasured rate must never render as a good one.

Each `Incident` also stores its `anomaly_score` and the `threshold` in force at
the time, so changing the threshold later lets you replay history and ask what
a different setting would have reported, instead of invalidating past records.

## Reporting honestly

State alongside any number:

1. The dataset, split, and that it does not overlap training data.
2. Class balance, and how it compares to the deployment base rate.
3. The threshold, and how it was chosen.
4. Absolute counts (TP/FP/FN/TN), not only ratios.
5. Expected false alerts per camera-hour.

If a figure has not been measured, the correct value to publish is
"not measured" — see `MODEL_CARD.md`, which currently says exactly that.
