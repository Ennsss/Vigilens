# backend/worker.py
"""Per-camera AI worker: reads a stream, tracks people, scores pose windows.

Handoff to the clip saver used to be a pickle written to a predictable path in
the working directory. Unpickling executes arbitrary code, so any local process
able to write that file achieved code execution as this user. Frames are now
written as ordinary images alongside a JSON manifest, and the saver only ever
parses JSON.
"""
import json
import os
import subprocess
import sys
import tempfile
import time

import cv2
import requests

sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from config import Config  # noqa: E402
from vigilens_core.processing.anomaly_detector import AnomalyDetector  # noqa: E402
from vigilens_core.processing.pose_estimator import PoseEstimator  # noqa: E402

STREAMING_SERVER_URL = os.environ.get('STREAM_SERVER_URL', 'http://127.0.0.1:8080')
STREAM_TOKEN = os.environ.get('STREAM_TOKEN')

# JPEG rather than PNG for the temporaries: this runs on the capture thread's
# budget, JPEG encodes roughly an order of magnitude faster, and the clips are
# re-encoded to H.264 afterwards anyway.
CLIP_IMAGE_EXT = '.jpg'
CLIP_JPEG_QUALITY = 95


def wait_for_stream_server(camera_id, max_retries=5, retry_delay=3):
    """Block until the stream relay reports ready.

    /ping must return 200. A 404 does not raise in requests, so checking only
    for absence of an exception - as this did originally - reported success
    against a server with no such route.
    """
    for i in range(max_retries):
        try:
            response = requests.get(f"{STREAMING_SERVER_URL}/ping", timeout=2)
            if response.status_code == 200:
                print(f"[{camera_id}] Stream server is ready.")
                return True
            print(f"[{camera_id}] Stream server returned HTTP "
                  f"{response.status_code} for /ping. Retrying... ({i + 1}/{max_retries})")
        except requests.exceptions.RequestException:
            print(f"[{camera_id}] Stream server not reachable. "
                  f"Retrying... ({i + 1}/{max_retries})")
        time.sleep(retry_delay)

    print(f"[{camera_id}] CRITICAL: Could not reach stream server. Shutting down.")
    return False


def push_frame(camera_id, annotated_frame):
    """Send one annotated frame to the relay. Best effort."""
    ok, img_encoded = cv2.imencode('.jpg', annotated_frame)
    if not ok:
        return
    headers = {'X-Stream-Token': STREAM_TOKEN} if STREAM_TOKEN else {}
    try:
        requests.post(
            f"{STREAMING_SERVER_URL}/upload_frame/{camera_id}",
            data=img_encoded.tobytes(), headers=headers, timeout=0.5,
        )
    except requests.exceptions.RequestException:
        pass


def dispatch_clip_saver(camera_id, frames_buffer, anomaly_index, fps, detection):
    """Write the ring buffer to disk and hand it to save_clip.py.

    Returns the manifest path, or None if nothing was written.
    """
    if not frames_buffer:
        return None

    staging_dir = tempfile.mkdtemp(prefix=f"vigilens_clip_{camera_id}_")
    encode_params = [int(cv2.IMWRITE_JPEG_QUALITY), CLIP_JPEG_QUALITY]

    for i, (original_frame, annotated_frame) in enumerate(frames_buffer):
        cv2.imwrite(os.path.join(staging_dir, f"orig_{i:06d}{CLIP_IMAGE_EXT}"),
                    original_frame, encode_params)
        cv2.imwrite(os.path.join(staging_dir, f"anno_{i:06d}{CLIP_IMAGE_EXT}"),
                    annotated_frame, encode_params)

    manifest = {
        'camera_id': camera_id,
        'frame_count': len(frames_buffer),
        'anomaly_frame_index': anomaly_index,
        'fps': float(fps),
        'image_ext': CLIP_IMAGE_EXT,
        'track_id': detection.track_id,
        'anomaly_score': float(detection.score),
        'threshold': float(detection.threshold),
    }
    manifest_path = os.path.join(staging_dir, 'manifest.json')
    with open(manifest_path, 'w') as f:
        json.dump(manifest, f)

    backend_dir = os.path.dirname(os.path.abspath(__file__))
    subprocess.Popen([sys.executable, "save_clip.py", staging_dir], cwd=backend_dir)
    return manifest_path


def process_camera_feed(camera_id, stream_url):
    if not wait_for_stream_server(camera_id):
        return

    print(f"[{camera_id}] Starting to process feed from: {stream_url}")

    try:
        pose_estimator = PoseEstimator()
        anomaly_detector = AnomalyDetector()
    except Exception as e:
        print(f"[{camera_id}] CRITICAL: Could not load AI models. Error: {e}")
        return

    is_webcam = stream_url.isdigit()
    stream_source = int(stream_url) if is_webcam else stream_url

    stride = Config.FRAME_STRIDE
    cooldown = Config.INCIDENT_COOLDOWN

    # Per-track, not global: one person's incident must not suppress detection
    # of a different person standing next to them.
    last_incident_at = {}

    while True:
        cap = cv2.VideoCapture(stream_source)
        if not cap.isOpened():
            print(f"[{camera_id}] Could not open stream. Retrying in 30s.")
            time.sleep(30)
            continue

        print(f"[{camera_id}] Connection successful. Monitoring continuously...")
        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        buffer_size = int(fps * 10)
        frames_buffer = []
        frame_number = 0

        # A reconnect is a discontinuity: identities and pose history from
        # before the drop are not valid after it.
        pose_estimator.reset_tracker()
        anomaly_detector.reset()

        while True:
            ret, frame = cap.read()
            if not ret:
                break
            frame_number += 1

            try:
                if frame_number % stride != 0:
                    # Still buffer skipped frames so clips play at full rate.
                    frames_buffer.append((frame.copy(), frame.copy()))
                    if len(frames_buffer) > buffer_size:
                        frames_buffer.pop(0)
                    continue

                results, tracked = pose_estimator.track(frame)
                annotated_frame = results.plot()

                frames_buffer.append((frame.copy(), annotated_frame.copy()))
                if len(frames_buffer) > buffer_size:
                    frames_buffer.pop(0)

                push_frame(camera_id, annotated_frame)

                if not tracked:
                    continue

                now = time.time()
                for detection in anomaly_detector.observe(tracked):
                    previous = last_incident_at.get(detection.track_id)
                    if previous is not None and (now - previous) < cooldown:
                        continue

                    last_incident_at[detection.track_id] = now
                    print(f"[{camera_id}] ANOMALY track={detection.track_id} "
                          f"score={detection.score:.5f}. Spawning clip saver...")
                    dispatch_clip_saver(
                        camera_id, frames_buffer, len(frames_buffer) - 1, fps, detection
                    )

                # Drop cooldown entries for tracks that are long gone.
                for track_id in [t for t, ts in last_incident_at.items()
                                 if now - ts > cooldown * 10]:
                    last_incident_at.pop(track_id, None)

            except Exception as e:
                print(f"[{camera_id}] An error occurred during frame processing: {e}")

        cap.release()
        print(f"[{camera_id}] Stream ended. Reconnecting...")


if __name__ == '__main__':
    if len(sys.argv) != 3:
        print("Usage: python worker.py <camera_id> <stream_url>")
        sys.exit(1)
    process_camera_feed(sys.argv[1], sys.argv[2])
