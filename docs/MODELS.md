# Model weights

The four checkpoints VigiLens needs are **not** stored in the repository. They
total roughly 105 MB, and binary blobs in git are re-downloaded on every clone
forever.

| File | Size | What it is |
|---|---|---|
| `yolov11s-pose.pt` | 20 MB | YOLOv11-small pose estimation (Ultralytics) |
| `shopformer_v2.pth` | 85 MB | Transformer trained to reconstruct GCAE pose tokens |
| `gcae_tokenizer_v2.pth` | 330 KB | Graph convolutional autoencoder, tokenizes pose windows |

All three go in `backend/models/`.

## Getting them

`yolov11s-pose.pt` is a public Ultralytics checkpoint and downloads
automatically on first use, or explicitly:

```bash
python -c "from ultralytics import YOLO; YOLO('yolov11s-pose.pt')"
mv yolov11s-pose.pt backend/models/
```

`shopformer_v2.pth` and `gcae_tokenizer_v2.pth` are trained by this project and
are published as assets on the GitHub release:

```bash
gh release download weights-v2 --repo Ennsss/Vigilens --dir backend/models
```

If that release does not exist yet, the checkpoints are still recoverable from
git history — they were tracked until the commit that introduced this file:

```bash
git show 9af1841~1:backend/models/shopformer_v2.pth   > backend/models/shopformer_v2.pth
git show 9af1841~1:backend/models/gcae_tokenizer_v2.pth > backend/models/gcae_tokenizer_v2.pth
```

## A note on repository size

Untracking these files stops the repo growing further, but it does **not** shrink
an existing clone: the blobs remain in history, so `git clone` still transfers
about 94 MB. Actually reclaiming that space requires rewriting history
(`git filter-repo --path backend/models --invert-paths`) followed by a force
push, which rewrites every commit hash and breaks existing clones and forks.
That is a deliberate, destructive operation — it has not been done here.

## Retraining

`backend/transformer_shoplifting.ipynb` is the training notebook.
`vigilens_core/processing/model_architectures.py` mirrors its Cell 4 exactly;
the two must be changed together or checkpoint loading will fail with a
state-dict mismatch.

Architecture constants live in `AnomalyDetector.ModelConfig` and must match the
notebook: `SEG_LEN=12`, 17 COCO keypoints, 2 input channels, GCAE output 64
channels, 4 transformer layers, 4 heads, feedforward 128.
