# backend/tests/test_anomaly_detector.py
"""Windowing and per-track isolation.

These exercise the real observe() / eviction / buffer-clearing logic while
substituting the neural scoring, so they run without the 105 MB of weights.
The bug this file exists to prevent: a single shared pose buffer fed with
detection index 0, which mixed different people's frames into one window.
"""
import numpy as np
import pytest

from vigilens_core.processing.anomaly_detector import AnomalyDetector

SEG_LEN = 4


class StubDetector(AnomalyDetector):
    """AnomalyDetector with the models replaced by an inspectable stub.

    __init__ is bypassed rather than mocked so that no checkpoint is touched;
    everything below score_window is the production implementation.
    """

    def __init__(self, threshold=1.0, seg_len=SEG_LEN, track_ttl_windows=5):
        self.threshold = threshold
        self.seg_len = seg_len
        self.track_ttl_windows = track_ttl_windows
        self._buffers = {}
        self._last_seen = {}
        self._window_index = 0
        self.scored_windows = []

    def score_window(self, poses):
        """Return the mean of the window's first coordinate.

        Deterministic, and a function of the whole window, so a window
        contaminated with another person's poses produces a different score.
        """
        if len(poses) != self.seg_len:
            raise ValueError(f"expected {self.seg_len} poses, got {len(poses)}")
        self.scored_windows.append([p.copy() for p in poses])
        return float(np.mean([p[0][0] for p in poses]))


def pose(value):
    """A (17, 2) keypoint array whose every coordinate is `value`."""
    return np.full((17, 2), float(value), dtype=np.float32)


def test_no_score_until_window_is_full():
    det = StubDetector()
    for i in range(SEG_LEN - 1):
        assert det.observe([('1', pose(i))]) == []
    assert det.scored_windows == []

    det.observe([('1', pose(0))])
    assert len(det.scored_windows) == 1


def test_two_people_get_separate_buffers():
    """The regression test for the original defect.

    Track A is fed 0.0 throughout and track B is fed 1.0. If both shared a
    buffer, the scored windows would contain a mix and score 0.5.
    """
    det = StubDetector(threshold=10.0)  # high, so nothing fires or clears

    for _ in range(SEG_LEN):
        det.observe([('A', pose(0.0)), ('B', pose(1.0))])

    assert len(det.scored_windows) == 2
    scores = sorted(np.mean([p[0][0] for p in w]) for w in det.scored_windows)
    assert scores == pytest.approx([0.0, 1.0])

    for window in det.scored_windows:
        values = {p[0][0] for p in window}
        assert len(values) == 1, f"window mixed poses from multiple tracks: {values}"


def test_interleaved_detection_order_does_not_corrupt_windows():
    """Tracks stay correct even when detection order flips between frames.

    This is precisely what broke the old index-0 approach: YOLO's ordering is
    not identity-stable, so 'the first detection' is a different person from
    frame to frame.
    """
    det = StubDetector(threshold=10.0)

    for i in range(SEG_LEN):
        frame = [('A', pose(0.0)), ('B', pose(1.0))]
        if i % 2:
            frame.reverse()
        det.observe(frame)

    for window in det.scored_windows:
        values = {p[0][0] for p in window}
        assert len(values) == 1


def test_detection_fires_only_above_threshold():
    det = StubDetector(threshold=0.5)

    for _ in range(SEG_LEN - 1):
        assert det.observe([('A', pose(0.2))]) == []
    assert det.observe([('A', pose(0.2))] ) == []  # mean 0.2, below threshold

    det.reset()
    for _ in range(SEG_LEN - 1):
        det.observe([('A', pose(0.9))])
    detections = det.observe([('A', pose(0.9))])
    assert len(detections) == 1
    assert detections[0].track_id == 'A'
    assert detections[0].score == pytest.approx(0.9)
    assert detections[0].threshold == 0.5


def test_buffer_clears_after_firing():
    """One event must not fire on every subsequent overlapping window."""
    det = StubDetector(threshold=0.5)

    for _ in range(SEG_LEN):
        det.observe([('A', pose(0.9))])
    # Buffer was cleared, so the next SEG_LEN-1 frames cannot fire.
    for _ in range(SEG_LEN - 1):
        assert det.observe([('A', pose(0.9))]) == []
    assert len(det.observe([('A', pose(0.9))])) == 1


def test_only_the_firing_track_is_cleared():
    det = StubDetector(threshold=0.5)

    for _ in range(SEG_LEN):
        det.observe([('A', pose(0.9)), ('B', pose(0.1))])

    # A fired and was cleared; B never fired and keeps its full buffer.
    assert len(det.active_tracks['A']) == 0
    assert len(det.active_tracks['B']) == SEG_LEN


def test_stale_tracks_are_evicted():
    det = StubDetector(threshold=10.0, track_ttl_windows=3)

    det.observe([('gone', pose(0.5))])
    assert 'gone' in det.active_tracks

    for _ in range(5):
        det.observe([('present', pose(0.5))])

    assert 'gone' not in det.active_tracks, "left-scene track leaks memory"
    assert 'present' in det.active_tracks


def test_reset_clears_all_state():
    det = StubDetector(threshold=10.0)
    for _ in range(SEG_LEN):
        det.observe([('A', pose(0.5))])
    assert det.active_tracks

    det.reset()
    assert det.active_tracks == {}
    assert det._window_index == 0


def test_none_keypoints_are_ignored():
    det = StubDetector(threshold=10.0)
    assert det.observe([('A', None)]) == []
    assert 'A' not in det.active_tracks


def test_observe_scores_reports_every_window_without_clearing():
    """The evaluation path must see the full score distribution."""
    det = StubDetector(threshold=0.001)  # would fire constantly via observe()

    for _ in range(SEG_LEN):
        det.observe_scores([('A', pose(0.9))])

    extra = det.observe_scores([('A', pose(0.9))])
    # Still full, so a score comes back on every frame - no threshold clearing.
    assert len(extra) == 1
    assert extra[0][0] == 'A'
    assert len(det.active_tracks['A']) == SEG_LEN


def test_score_window_rejects_wrong_length():
    det = StubDetector()
    with pytest.raises(ValueError):
        det.score_window([pose(0.0)] * (SEG_LEN + 1))
