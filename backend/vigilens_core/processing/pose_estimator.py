# backend/vigilens_core/processing/pose_estimator.py
"""Pose estimation with persistent multi-person tracking.

The detector downstream models how one person's pose evolves over time, which
only works if consecutive poses actually belong to the same person. YOLO's
detection order does not provide that: box 0 in frame N and box 0 in frame N+1
can be different people. So this wrapper runs the tracker rather than plain
prediction, and hands the detector poses already grouped by track id.
"""
import os

from ultralytics import YOLO

from config import BASE_DIR

# Bundled with ultralytics; no extra download needed.
DEFAULT_TRACKER = os.environ.get('TRACKER_CONFIG', 'bytetrack.yaml')


class PoseEstimator:
    def __init__(self, tracker=DEFAULT_TRACKER):
        model_path = os.path.join(BASE_DIR, 'models', 'yolov11s-pose.pt')
        if not os.path.exists(model_path):
            raise FileNotFoundError(
                f"Model file not found at {model_path}. "
                "Fetch the weights as described in docs/MODELS.md."
            )
        print(f"Loading YOLOv11 pose model from: {model_path}")
        self.model = YOLO(model_path)
        self.tracker = tracker
        print(f"YOLOv11 model loaded successfully (tracker: {tracker}).")

    def track(self, frame):
        """Run pose estimation with identity tracking on one frame.

        Returns:
            (results, tracked) where `results` is the raw ultralytics result
            (used for annotation) and `tracked` is a list of
            (track_id: str, keypoints: np.ndarray of shape (17, 2)).

            Detections the tracker could not assign an id to are omitted rather
            than guessed at: appending an unidentified pose to a track's history
            is exactly what corrupts the temporal signal.
        """
        results = self.model.track(
            frame, persist=True, tracker=self.tracker, verbose=False
        )[0]

        tracked = []
        if results.keypoints is None or results.boxes is None:
            return results, tracked

        ids = results.boxes.id
        if ids is None:
            # Tracker has no confirmed identities in this frame.
            return results, tracked

        keypoints = results.keypoints.xyn.cpu().numpy()
        ids = ids.int().cpu().tolist()

        for track_id, kp in zip(ids, keypoints, strict=True):
            tracked.append((str(track_id), kp))

        return results, tracked

    def estimate_pose(self, frame):
        """Single-frame pose estimation with no tracking.

        Kept for annotation-only paths (drawing skeletons onto clip frames),
        where identity is irrelevant. Do not use it to build pose sequences.
        """
        return self.model(frame, verbose=False)[0]

    def reset_tracker(self):
        """Clear tracker state between independent videos.

        persist=True keeps identities across calls, which is what we want
        within one video and wrong across two: a fresh upload would otherwise
        inherit the previous one's ids and history.
        """
        predictor = getattr(self.model, 'predictor', None)
        trackers = getattr(predictor, 'trackers', None) if predictor else None
        if not trackers:
            return
        for tracker in trackers:
            if hasattr(tracker, 'reset'):
                tracker.reset()
            else:  # older ultralytics
                tracker.tracked_stracks = []
                tracker.lost_stracks = []
                tracker.removed_stracks = []
                tracker.frame_id = 0
