# backend/vigilens_core/processing/anomaly_detector.py
"""Pose-sequence novelty scoring, per tracked person.

What this measures
------------------
A GCAE tokenizes a window of SEG_LEN skeleton frames; a transformer
(Shopformer) is trained to reconstruct those tokens. The score is the mean
squared reconstruction error. A high score means "this pose sequence does not
look like the training distribution" - it is a NOVELTY score, not a theft
classifier. Treating it as evidence of shoplifting is an interpretation layered
on top, and one that needs measured precision to justify. See MODEL_CARD.md.

Per-track state
---------------
Every window handed to the model must contain poses from one person only.
Buffers are therefore keyed by tracker id. An earlier version kept a single
shared buffer fed with detection index 0, which in any multi-person scene
stacked frames from different people into one window and made the temporal
model meaningless.
"""
import os
from collections import deque, namedtuple

import numpy as np
import torch
import torch.nn as nn

from config import BASE_DIR
from config import Config as AppConfig

from .model_architectures import GCAE, Shopformer

# COCO-17 skeleton edges, used to build the graph adjacency matrix.
SKELETON_EDGES = [
    (0, 1), (0, 2), (1, 3), (2, 4), (5, 6), (5, 7), (7, 9), (6, 8), (8, 10),
    (11, 12), (5, 11), (6, 12), (11, 13), (13, 15), (12, 14), (14, 16),
]

Detection = namedtuple('Detection', ['track_id', 'score', 'threshold'])


class ModelConfig:
    """Architecture constants. These must match the training notebook."""
    DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    GCAE_IN_CHANNELS = 2
    GCAE_NUM_NODES = 17
    GCAE_TEMPORAL_KERNEL = 9
    GCAE_OUTPUT_CHANNELS = 64
    TOKEN_EMBEDDING_DIM = GCAE_OUTPUT_CHANNELS * GCAE_NUM_NODES
    TRANSFORMER_LAYERS = 4
    TRANSFORMER_HEADS = 4
    TRANSFORMER_FF_DIM = 128
    GCAE_CHECKPOINT = os.path.join(BASE_DIR, 'models', 'gcae_tokenizer_v2.pth')
    TRANSFORMER_CHECKPOINT = os.path.join(BASE_DIR, 'models', 'shopformer_v2.pth')


class AnomalyDetector:
    def __init__(self, threshold=None, seg_len=None, track_ttl_windows=None, device=None):
        """
        Args:
            threshold: reconstruction-error cutoff. Defaults to
                Config.ANOMALY_THRESHOLD (env-overridable). Passed explicitly by
                the evaluation harness, which sweeps it.
            seg_len: frames per detection window.
            track_ttl_windows: drop a track's buffer after this many windows
                without seeing it.
            device: torch device override, for CPU-only test runs.
        """
        self.model_config = ModelConfig()
        self.device = device or self.model_config.DEVICE

        self.threshold = AppConfig.ANOMALY_THRESHOLD if threshold is None else threshold
        self.seg_len = AppConfig.SEG_LEN if seg_len is None else seg_len
        self.track_ttl_windows = (
            AppConfig.TRACK_TTL_WINDOWS if track_ttl_windows is None else track_ttl_windows
        )

        print(f"AnomalyDetector using device: {self.device} "
              f"(threshold={self.threshold}, seg_len={self.seg_len})")

        print("Loading GCAE Tokenizer model...")
        self.gcae = GCAE(
            self.model_config.GCAE_IN_CHANNELS,
            self.model_config.GCAE_NUM_NODES,
            self.model_config.GCAE_TEMPORAL_KERNEL,
        )
        self.gcae.load_state_dict(
            torch.load(self.model_config.GCAE_CHECKPOINT, map_location=self.device)
        )
        self.gcae.to(self.device).eval()
        self.gcae_encoder = self.gcae.encoder.eval()
        print("GCAE model loaded successfully.")

        print("Loading Shopformer Transformer model...")
        self.shopformer = Shopformer(
            token_embedding_dim=self.model_config.TOKEN_EMBEDDING_DIM,
            num_heads=self.model_config.TRANSFORMER_HEADS,
            num_layers=self.model_config.TRANSFORMER_LAYERS,
            feedforward_dim=self.model_config.TRANSFORMER_FF_DIM,
        )
        self.shopformer.load_state_dict(
            torch.load(self.model_config.TRANSFORMER_CHECKPOINT, map_location=self.device)
        )
        self.shopformer.to(self.device).eval()
        print("Shopformer model loaded successfully.")

        self.loss_fn = nn.MSELoss()
        self.A_tensor = self._build_adjacency_matrix()

        # track_id -> deque of the last seg_len poses for that person
        self._buffers = {}
        # track_id -> window index when last seen, for TTL eviction
        self._last_seen = {}
        self._window_index = 0

    def _build_adjacency_matrix(self):
        n = self.model_config.GCAE_NUM_NODES
        A = np.zeros((n, n))
        for i in range(n):
            A[i, i] = 1
        for i, j in SKELETON_EDGES:
            A[i, j] = A[j, i] = 1
        return torch.from_numpy(A).float().unsqueeze(0).to(self.device)

    # --- Scoring -------------------------------------------------------------

    def score_window(self, poses):
        """Score one complete window of poses from a single person.

        Args:
            poses: sequence of seg_len arrays, each (17, 2) normalized xy.

        Returns:
            float reconstruction error.
        """
        if len(poses) != self.seg_len:
            raise ValueError(
                f"score_window expects exactly {self.seg_len} poses, got {len(poses)}"
            )

        with torch.no_grad():
            # (T, V, C) -> (C, T, V) -> (1, C, T, V)
            input_array = np.stack(poses, axis=0)
            input_array = np.transpose(input_array, (2, 0, 1))
            input_tensor = torch.from_numpy(input_array).unsqueeze(0).float().to(self.device)

            tokens = input_tensor
            for layer in self.gcae_encoder:
                tokens, _ = layer(tokens, self.A_tensor)

            reconstructed_tokens = self.shopformer(tokens)

            # Shopformer flattens (N, C, T, V) to (N, T, C*V) internally; match
            # that shape for the loss.
            n, c, t, v = tokens.size()
            tokens_for_loss = tokens.permute(0, 2, 1, 3).contiguous().view(n, t, -1)

            return self.loss_fn(reconstructed_tokens, tokens_for_loss).item()

    def observe(self, tracked):
        """Feed one frame's tracked poses in and return any detections.

        Args:
            tracked: list of (track_id, keypoints) from PoseEstimator.track().

        Returns:
            list[Detection] for tracks whose current window exceeds the
            threshold. A firing track's buffer is cleared, so it needs a fresh
            seg_len frames before it can fire again - without that, one event
            would trigger on every overlapping window.
        """
        self._window_index += 1
        detections = []

        for track_id, keypoints in tracked:
            if keypoints is None:
                continue

            buf = self._buffers.get(track_id)
            if buf is None:
                buf = deque(maxlen=self.seg_len)
                self._buffers[track_id] = buf
            buf.append(np.asarray(keypoints, dtype=np.float32))
            self._last_seen[track_id] = self._window_index

            if len(buf) < self.seg_len:
                continue

            score = self.score_window(list(buf))
            if score > self.threshold:
                print(f"Anomaly: track={track_id} score={score:.5f} "
                      f"threshold={self.threshold}")
                detections.append(Detection(track_id, score, self.threshold))
                buf.clear()

        self._evict_stale_tracks()
        return detections

    def observe_scores(self, tracked):
        """Score every full window in this frame without firing or clearing.

        This is what the evaluation harness uses: it needs the raw score
        distribution over all windows to sweep the threshold, so buffers must
        not be cleared by threshold crossings the way observe() does.

        Returns:
            list[(track_id, score)] for tracks whose buffer is full.
        """
        self._window_index += 1
        scores = []

        for track_id, keypoints in tracked:
            if keypoints is None:
                continue

            buf = self._buffers.get(track_id)
            if buf is None:
                buf = deque(maxlen=self.seg_len)
                self._buffers[track_id] = buf
            buf.append(np.asarray(keypoints, dtype=np.float32))
            self._last_seen[track_id] = self._window_index

            if len(buf) == self.seg_len:
                scores.append((track_id, self.score_window(list(buf))))

        self._evict_stale_tracks()
        return scores

    def _evict_stale_tracks(self):
        """Forget tracks that have left the scene, so memory stays bounded."""
        cutoff = self._window_index - self.track_ttl_windows
        stale = [tid for tid, seen in self._last_seen.items() if seen < cutoff]
        for tid in stale:
            self._buffers.pop(tid, None)
            self._last_seen.pop(tid, None)

    def reset(self):
        """Drop all per-track state. Call between independent videos."""
        self._buffers.clear()
        self._last_seen.clear()
        self._window_index = 0

    @property
    def active_tracks(self):
        return dict(self._buffers)
