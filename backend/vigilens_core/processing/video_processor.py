# backend/vigilens_core/processing/video_processor.py
"""Offline analysis of an uploaded video.

Two things differ from the original implementation, and both change results:

1. Analysis no longer stops at the first anomaly. It used to `break` out of the
   loop, so an uploaded video could yield at most one incident and everything
   after the first flag went unexamined - unusable for reviewing recorded
   footage.
2. Pose windows are built per tracked person, and inference runs on every
   FRAME_STRIDE-th frame using the same stride as the live path. The window
   spans SEG_LEN * FRAME_STRIDE source frames either way, so a threshold
   calibrated on one path means the same thing on the other.
"""
import os
import shutil
import subprocess
import uuid

from flask import current_app

from ..database.models import Incident, SystemSettings, Task, db, utc_now

# cv2 is imported inside the functions that use it, for the same reason as the
# models: registering the API blueprints should not require the CV stack.

# Models are large and slow to load, so they are shared across uploads - but
# lazily, so that importing this module (in tests, or to run a CLI command) does
# not require the weights to be present.
_pose_estimator = None
_anomaly_detector = None


def get_models():
    """Return the shared (pose_estimator, anomaly_detector), loading on demand.

    torch and ultralytics are imported here rather than at module scope so that
    creating the Flask app - and therefore testing the API - does not pull in
    the whole CV stack.

    Raises:
        FileNotFoundError: if the weights are missing. See docs/MODELS.md.
    """
    global _pose_estimator, _anomaly_detector
    from .anomaly_detector import AnomalyDetector
    from .pose_estimator import PoseEstimator

    if _pose_estimator is None:
        _pose_estimator = PoseEstimator()
    if _anomaly_detector is None:
        _anomaly_detector = AnomalyDetector()
    return _pose_estimator, _anomaly_detector


def analyze_video(video_path, task_id, app_context):
    """Analyze a video, update task progress, and record every anomaly found."""
    import cv2

    with app_context:
        task = db.session.get(Task, task_id)
        if not task:
            print(f"Task {task_id} not found.")
            return

        try:
            task.status = 'processing'
            db.session.commit()

            pose_estimator, anomaly_detector = get_models()

            # Track ids and pose history must not leak between videos.
            pose_estimator.reset_tracker()
            anomaly_detector.reset()

            stride = current_app.config['FRAME_STRIDE']
            max_incidents = current_app.config['MAX_INCIDENTS_PER_VIDEO']
            cooldown_s = current_app.config['INCIDENT_COOLDOWN']

            cap = cv2.VideoCapture(video_path)
            if not cap.isOpened():
                raise RuntimeError(f"Could not open video file {video_path}")

            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            fps = cap.get(cv2.CAP_PROP_FPS) or 30
            cooldown_frames = int(cooldown_s * fps)

            frame_count = 0
            events = []                  # (frame_index, track_id, score, threshold)
            last_fire_frame = {}         # track_id -> frame index of last incident
            capped = False

            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                frame_count += 1

                if frame_count % 15 == 0 and total_frames > 0:
                    progress = int((frame_count / total_frames) * 100)
                    task.progress = min(progress, 99)
                    db.session.commit()

                if frame_count % stride != 0:
                    continue

                _, tracked = pose_estimator.track(frame)
                if not tracked:
                    continue

                for det in anomaly_detector.observe(tracked):
                    previous = last_fire_frame.get(det.track_id)
                    if previous is not None and (frame_count - previous) < cooldown_frames:
                        continue  # same person, still inside the cooldown
                    last_fire_frame[det.track_id] = frame_count
                    events.append((frame_count, det.track_id, det.score, det.threshold))

                if len(events) >= max_incidents:
                    capped = True
                    print(f"Task {task_id}: hit MAX_INCIDENTS_PER_VIDEO "
                          f"({max_incidents}) at frame {frame_count} of "
                          f"{total_frames}. Remaining footage was NOT analyzed.")
                    break

            cap.release()

            if not events:
                task.status = 'complete'
                task.progress = 100
                task.incident_id = None
                db.session.commit()
                print(f"Analysis for task {task_id} complete. No anomalies detected.")
                return

            print(f"Task {task_id}: {len(events)} anomal"
                  f"{'y' if len(events) == 1 else 'ies'} found. Saving clips...")
            task.progress = 99
            db.session.commit()

            incidents = []
            for frame_index, track_id, score, threshold in events:
                incident = save_incident_clips(
                    video_path, frame_index, fps, current_app._get_current_object(),
                    track_id=track_id, anomaly_score=score, threshold=threshold,
                )
                incidents.append(incident)

            task.status = 'complete'
            task.progress = 100
            # Task.incident_id holds a single incident, so it points at the
            # first one; the rest are reachable from the incident list.
            task.incident_id = incidents[0].id
            db.session.commit()

            suffix = " (incident cap reached)" if capped else ""
            print(f"Task {task_id} completed with {len(incidents)} incident(s){suffix}.")

        except Exception as e:
            print(f"!!! Analysis for task {task_id} FAILED: {e}")
            db.session.rollback()
            task_db = db.session.get(Task, task_id)
            if task_db:
                task_db.status = 'error'
                task_db.progress = 0
                db.session.commit()


def save_incident_clips(video_path, anomaly_frame, fps, app, track_id=None,
                        anomaly_score=None, threshold=None):
    """Extract the clip around an anomaly and record the Incident."""
    import cv2

    pose_estimator, _ = get_models()

    base_filename = os.path.splitext(os.path.basename(video_path))[0]
    timestamp_str = utc_now().strftime("%Y%m%d%H%M%S")
    unique_id = str(uuid.uuid4())[:8]
    # The unique id is in the filename because one video can now produce
    # several incidents within the same second.
    stem = f"{base_filename}_{timestamp_str}_{unique_id}"

    thumb_fname = f"{stem}_thumb.jpg"
    orig_clip_fname = f"{stem}_orig.mp4"
    anno_clip_fname = f"{stem}_anno.mp4"

    processed_folder_setting = SystemSettings.query.filter_by(key='processed_data_folder').first()
    if processed_folder_setting:
        processed_folder = processed_folder_setting.value
    else:
        processed_folder = app.config['PROCESSED_DATA_FOLDER']

    os.makedirs(processed_folder, exist_ok=True)

    thumb_path = os.path.join(processed_folder, thumb_fname)
    orig_clip_path = os.path.join(processed_folder, orig_clip_fname)
    anno_clip_path = os.path.join(processed_folder, anno_clip_fname)

    temp_frame_folder = os.path.join(processed_folder, f"temp_clip_{timestamp_str}_{unique_id}")
    os.makedirs(temp_frame_folder, exist_ok=True)

    cap = cv2.VideoCapture(video_path)
    start_frame = max(0, int(anomaly_frame - (fps * 5)))
    end_frame = min(int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), int(anomaly_frame + (fps * 2)))
    cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)

    current_frame = start_frame
    frame_index = 0
    thumbnail_saved = False

    try:
        while current_frame <= end_frame:
            ret, frame = cap.read()
            if not ret:
                break

            cv2.imwrite(os.path.join(temp_frame_folder, f"orig_{frame_index:06d}.png"), frame)

            # Annotation only - no identity needed here, so this must not go
            # through the tracker and disturb its state.
            results = pose_estimator.estimate_pose(frame)
            annotated_frame = results.plot()
            cv2.imwrite(os.path.join(temp_frame_folder, f"anno_{frame_index:06d}.png"),
                        annotated_frame)

            # >= rather than == so a thumbnail is still written when the exact
            # anomaly frame is not landed on.
            if current_frame >= anomaly_frame and not thumbnail_saved:
                cv2.imwrite(thumb_path, annotated_frame)
                thumbnail_saved = True
            current_frame += 1
            frame_index += 1
    finally:
        cap.release()

    try:
        frame_files = [f for f in os.listdir(temp_frame_folder) if f.startswith('orig_')]
        if not frame_files:
            raise RuntimeError("No frame files found for FFmpeg processing")

        print(f"Found {len(frame_files)} frames to process with FFmpeg")
        _encode(os.path.join(temp_frame_folder, 'orig_%06d.png'), orig_clip_path, fps)
        _encode(os.path.join(temp_frame_folder, 'anno_%06d.png'), anno_clip_path, fps)
        print("FFmpeg processing completed successfully")
    finally:
        if os.path.exists(temp_frame_folder):
            print(f"Cleaning up temporary directory: {temp_frame_folder}")
            shutil.rmtree(temp_frame_folder, ignore_errors=True)

    new_incident = Incident(
        timestamp=utc_now(),
        camera_id="CAM-02-UPLOADED",
        tracker_id=track_id,
        anomaly_score=anomaly_score,
        threshold=threshold,
        original_clip_path=orig_clip_fname,
        annotated_clip_path=anno_clip_fname,
        thumbnail_path=thumb_fname,
    )
    db.session.add(new_incident)
    db.session.commit()
    return new_incident


def _encode(input_pattern, output_path, fps):
    """Stitch a numbered PNG sequence into an H.264 clip."""
    cmd = [
        'ffmpeg', '-y', '-start_number', '0', '-framerate', str(fps),
        '-i', input_pattern, '-c:v', 'libx264', '-pix_fmt', 'yuv420p', output_path,
    ]
    print(f"Running FFmpeg command: {' '.join(cmd)}")
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as e:
        print(f"FFmpeg failed with exit code {e.returncode}")
        print(f"STDERR: {e.stderr}")
        raise RuntimeError(f"FFmpeg processing failed: {e.stderr}") from e
