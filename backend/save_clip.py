# backend/save_clip.py
"""Encode a live-detection clip and record the Incident.

Invoked as: python save_clip.py <staging_dir>

The staging directory is produced by worker.py and holds numbered orig_/anno_
images plus a manifest.json. It used to be a pickle, which meant this process
executed whatever was in that file; only JSON is parsed now, and the frames are
read as images.
"""
import json
import os
import shutil
import subprocess
import sys

import cv2

sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from vigilens_core import create_app  # noqa: E402
from vigilens_core.database.models import Incident, db, utc_now  # noqa: E402

REQUIRED_KEYS = {'camera_id', 'frame_count', 'anomaly_frame_index', 'fps', 'image_ext'}


def load_manifest(staging_dir):
    manifest_path = os.path.join(staging_dir, 'manifest.json')
    with open(manifest_path, 'r') as f:
        manifest = json.load(f)

    missing = REQUIRED_KEYS - manifest.keys()
    if missing:
        raise ValueError(f"manifest.json is missing keys: {sorted(missing)}")
    return manifest


def encode(input_pattern, output_path, fps, camera_id):
    cmd = [
        'ffmpeg', '-y', '-start_number', '0', '-framerate', str(fps),
        '-i', input_pattern, '-c:v', 'libx264', '-pix_fmt', 'yuv420p', output_path,
    ]
    print(f"[{camera_id}-SAVER] Running: {' '.join(cmd)}")
    subprocess.run(cmd, check=True, capture_output=True, text=True)


def save_live_incident(staging_dir, manifest):
    camera_id = manifest['camera_id']
    fps = manifest['fps']
    ext = manifest['image_ext']
    anomaly_index = manifest['anomaly_frame_index']

    print(f"[{camera_id}-SAVER] Process started. Encoding incident clips...")

    app = create_app()
    app.app_context().push()

    base_filename = f"live_{camera_id.replace('-', '').lower()}"
    timestamp_str = utc_now().strftime("%Y%m%d%H%M%S")
    # The staging directory name is unique per detection, so reuse its suffix to
    # keep two incidents in the same second from colliding.
    unique_id = os.path.basename(staging_dir.rstrip(os.sep))[-8:]
    stem = f"{base_filename}_{timestamp_str}_{unique_id}"

    thumb_fname = f"{stem}_thumb.jpg"
    orig_clip_fname = f"{stem}_orig.mp4"
    anno_clip_fname = f"{stem}_anno.mp4"

    processed_folder = app.config['PROCESSED_DATA_FOLDER']
    os.makedirs(processed_folder, exist_ok=True)

    thumb_path = os.path.join(processed_folder, thumb_fname)
    orig_clip_path = os.path.join(processed_folder, orig_clip_fname)
    anno_clip_path = os.path.join(processed_folder, anno_clip_fname)

    try:
        # Thumbnail: the annotated frame at the moment of detection.
        anomaly_anno = os.path.join(staging_dir, f"anno_{anomaly_index:06d}{ext}")
        if os.path.exists(anomaly_anno):
            frame = cv2.imread(anomaly_anno)
            if frame is not None:
                cv2.imwrite(thumb_path, frame)
        else:
            print(f"[{camera_id}-SAVER] WARNING: no annotated frame at "
                  f"index {anomaly_index}; thumbnail skipped.")

        print(f"[{camera_id}-SAVER] Stitching {manifest['frame_count']} frames...")
        encode(os.path.join(staging_dir, f"orig_%06d{ext}"), orig_clip_path, fps, camera_id)
        encode(os.path.join(staging_dir, f"anno_%06d{ext}"), anno_clip_path, fps, camera_id)
        print(f"[{camera_id}-SAVER] FFmpeg processing completed successfully")

    except subprocess.CalledProcessError as e:
        print(f"[{camera_id}-SAVER] FFmpeg failed with exit code {e.returncode}")
        print(f"[{camera_id}-SAVER] STDERR: {e.stderr}")
        return
    finally:
        shutil.rmtree(staging_dir, ignore_errors=True)

    new_incident = Incident(
        timestamp=utc_now(),
        camera_id=camera_id,
        tracker_id=manifest.get('track_id'),
        anomaly_score=manifest.get('anomaly_score'),
        threshold=manifest.get('threshold'),
        original_clip_path=orig_clip_fname,
        annotated_clip_path=anno_clip_fname,
        thumbnail_path=thumb_fname,
    )
    db.session.add(new_incident)
    db.session.commit()
    print(f"[{camera_id}-SAVER] Added Incident #{new_incident.id} to DB. Exiting.")


if __name__ == '__main__':
    if len(sys.argv) != 2:
        print("Usage: python save_clip.py <staging_dir>")
        sys.exit(1)

    staging = sys.argv[1]
    if not os.path.isdir(staging):
        print(f"Staging directory not found: {staging}")
        sys.exit(1)

    try:
        parsed = load_manifest(staging)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Unusable manifest in {staging}: {exc}")
        shutil.rmtree(staging, ignore_errors=True)
        sys.exit(1)

    save_live_incident(staging, parsed)
