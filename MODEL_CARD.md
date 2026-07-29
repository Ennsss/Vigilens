# Model card: VigiLens pose-anomaly detector

Last updated: 2026-07-30

## Summary in one paragraph

VigiLens scores short windows of a tracked person's skeleton against a model of
"normal" movement and raises an incident when a window looks unusual. It is a
**novelty detector over pose sequences**. It does not detect theft, and it does
not identify people. Its output is a prompt for a human to review footage —
never a conclusion about what someone did.

## Intended use

- Directing a human reviewer's attention to segments of recorded footage that
  may be worth watching, in a retail setting, with the operator's consent to be
  recorded.
- Research into skeleton-based anomaly detection.

## Out-of-scope use

Do not use this system to:

- Accuse, detain, ban, or prosecute anyone. An incident is not evidence.
- Take any automated action against a person. Every incident requires human
  adjudication before anything happens.
- Identify individuals or track them between cameras or across visits. Track ids
  are per-stream and reset on reconnect, by design.
- Monitor a workforce, or any setting where the recorded people have not been
  told they are recorded.
- Operate anywhere the law requires an accuracy or bias assessment that has not
  been done — see **Performance**, which is currently empty.

## How it works

```
frame -> YOLOv11s-pose -> ByteTrack (identity)
      -> per-track window of 12 poses (spanning 36 source frames)
      -> GCAE tokenizer (graph conv autoencoder over the COCO-17 skeleton)
      -> Shopformer transformer reconstructs the tokens
      -> score = mean squared reconstruction error
      -> score > ANOMALY_THRESHOLD  =>  incident
```

Inputs are normalized 2D keypoints only. **No pixels reach the anomaly model** —
it never sees faces, skin tone, or clothing. That constrains some bias
pathways but does not eliminate them: body shape, height, gait, mobility-aid
use, and carrying a bag or a child all change a skeleton sequence, and the
upstream pose estimator has its own well-documented demographic error
differences.

## Performance

**Not measured.**

This is not a placeholder for a number that exists elsewhere. As of this
writing, no ROC curve, precision figure, recall figure, or false-positive rate
has been computed for this system on any labeled dataset.

What is known:

| Quantity | Value |
|---|---|
| ROC AUC | not measured |
| Precision at the default threshold | not measured |
| Recall at the default threshold | not measured |
| False-positive rate | not measured |
| False alerts per camera-hour | not measured |
| Bias across demographic or body-type groups | not measured |
| Training dataset and split | not documented in this repository |

The default threshold, `ANOMALY_THRESHOLD = 0.015`, was chosen before any of
this was measured and is best understood as an arbitrary constant. It is
retained as the default only so that behaviour does not change silently.

`docs/EVALUATION.md` describes exactly how to fill this table in, and
`backend/scripts/evaluate.py` is the harness that produces it. Until those
numbers exist, any claim about how well VigiLens works is unsupported —
including claims made in earlier versions of this project's README.

## Known limitations

- **Uncalibrated threshold.** The single most important number in the system is
  unvalidated. See above.
- **Novelty, not intent.** Unusual movement is not wrongdoing. Someone reaching
  for a high shelf, crouching to help a child, using a crutch, or having a
  seizure all produce unusual pose sequences. The model cannot distinguish
  these from concealment, and there is no reason to expect it to.
- **Tracking failures propagate.** If ByteTrack swaps two identities, the window
  after the swap mixes two people's poses and the score is meaningless. Crowding
  and occlusion make this more likely — exactly the conditions a busy shop has.
- **Requires a full window.** A person visible for fewer than 12 sampled frames
  is never scored. The evaluation harness reports such clips as skipped rather
  than as normal.
- **No cross-camera or cross-visit continuity**, deliberately.
- **Single-class training.** The model learns "normal" from one distribution.
  A different store layout, camera angle, or height changes what counts as
  novel, and the threshold does not transfer.

## Ethical considerations

**The harm is asymmetric.** A missed event costs a retailer some stock. A false
positive means a real person is watched, suspected, and possibly approached over
something they did not do. Those are not symmetric costs, which is why
`docs/EVALUATION.md` recommends choosing the operating point by a tolerable
false-positive rate rather than by maximizing F1.

**Automation bias is the main deployment risk.** An interface that presents
model output as "suspicious activity detected" invites operators to confirm what
they were told rather than judge for themselves. Incidents should be described
to reviewers as "unusual movement, unreviewed", and the reviewer should be able
to record "nothing happened" as easily as "confirmed".

**Base rates make precision look better than it is.** On a balanced test set,
precision can appear high. In a shop, the fraction of person-windows involving
theft is very small, so even a low false-positive rate produces far more false
alerts than true ones. Report expected false alerts per camera-hour, not only
ratios.

**Consent and notice.** People recorded by this system should know it exists.
That is a legal requirement in many jurisdictions and a reasonable expectation
everywhere.

## Human review — implemented

Incidents carry a review trail so that the deployed false-positive rate is
measurable rather than asserted:

- `POST /api/incidents/<id>/review` with
  `{"outcome": "confirmed" | "false_positive" | "inconclusive"}`
- `GET /api/incidents/review-stats` returns precision and false-positive rate
  over adjudicated incidents only, and `null` — never `0` — when nothing has
  been adjudicated.

Each incident also stores the `anomaly_score` that triggered it and the
`threshold` in force at the time, so a recalibration can be replayed against
history instead of invalidating it.

## Data handling

- Incident clips, thumbnails and the SQLite database stay on the host. Nothing
  is uploaded anywhere.
- Clips and thumbnails are served only to authenticated sessions
  (`/processed/<file>` requires login).
- Live footage reaches a browser only via `/api/stream/<id>`, also behind
  authentication. The internal relay is bound to loopback.
- **Retention is not automated.** Clips accumulate in
  `backend/processed_data/` until deleted by hand. Anyone deploying this needs a
  retention policy and a job that enforces it; neither ships with the project.
  This is a genuine gap, recorded here rather than described as a feature.

## Provenance and attribution

The architecture is a reimplementation of the definitions in Cell 4 of
`backend/transformer_shoplifting.ipynb`. The components derive from published
work that this repository should cite properly:

- The spatial-temporal graph convolution (`st_gcn`, `ConvTemporalGraphical`)
  follows **ST-GCN**, Yan, Xiong & Lin, *Spatial Temporal Graph Convolutional
  Networks for Skeleton-Based Action Recognition*, AAAI 2018.
- The pose-token-plus-transformer anomaly formulation is named "Shopformer" in
  the notebook, which suggests a specific upstream paper. **The exact reference
  has not been confirmed and is therefore not cited here.** Whoever trained
  these weights should add it; a guessed citation would be worse than none.
- Pose estimation and tracking use **Ultralytics YOLOv11** and **ByteTrack**.

If any part of this is original work rather than a reimplementation, say so
explicitly — the current wording credits a notebook cell, which does not
establish authorship either way.

## Maintenance

Anyone changing the detector should update this card in the same commit,
particularly the Performance table. A model card that lags the model is worse
than none, because it looks like a claim.
