# backend/vigilens_core/processing/video_processor.py
import os
import cv2
import time
import shutil
import subprocess
from datetime import datetime
from ..database.models import db, Incident, Task, SystemSettings
from .pose_estimator import PoseEstimator
from .anomaly_detector import AnomalyDetector

try:
    pose_estimator = PoseEstimator()
    anomaly_detector = AnomalyDetector()
except FileNotFoundError as e:
    print(f"CRITICAL ERROR: {e}"); pose_estimator = None; anomaly_detector = None

def analyze_video(video_path, task_id, app_context):
    """Analyzes a video, updates progress, and saves clips if an anomaly is found."""
    with app_context:
        task = Task.query.get(task_id)
        if not task:
            print(f"Task {task_id} not found.")
            return
        
        try:
            task.status = 'processing'
            db.session.commit()

            if not pose_estimator:
                raise Exception("Pose estimation model not loaded.")
            
            cap = cv2.VideoCapture(video_path)
            if not cap.isOpened():
                raise Exception(f"Could not open video file {video_path}")

            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            frame_count = 0
            fps = cap.get(cv2.CAP_PROP_FPS) or 30
            anomaly_frame = -1
            
            # --- Main Analysis Loop ---
            while True:
                ret, frame = cap.read()
                if not ret:
                    break # End of video
                frame_count += 1
                
                # Update progress in the database periodically
                if frame_count % 15 == 0 and total_frames > 0:
                    progress = int((frame_count / total_frames) * 100)
                    task.progress = min(progress, 99) # Cap at 99% until fully complete
                    db.session.commit()

                # Run AI logic less frequently to save resources
                if frame_count % 3 == 0:
                    results = pose_estimator.estimate_pose(frame)
                    keypoints_data = results.keypoints.xyn.cpu().numpy()
                    keypoints = keypoints_data[0] if len(keypoints_data) > 0 else None
                    if keypoints is not None and anomaly_detector.predict(keypoints):
                        anomaly_frame = frame_count
                        print(f"Anomaly detected at frame {anomaly_frame}!")
                        break # Stop analysis, proceed to save clip
            cap.release()
            
            # --- Post-Analysis Processing ---
            if anomaly_frame != -1:
                print(f"Task {task_id}: Anomaly found. Now saving clips...")
                task.progress = 99 # Show user that saving has started
                db.session.commit()
                # The save function will create the incident and return it
                new_incident = save_incident_clips(video_path, anomaly_frame, fps, app_context.app)
                task.status = 'complete'
                task.progress = 100
                task.incident_id = new_incident.id
                db.session.commit()
                print(f"Task {task_id} completed successfully with Incident #{new_incident.id}.")
            else:
                task.status = 'complete'
                task.progress = 100
                task.incident_id = None
                db.session.commit()
                print(f"Analysis for task {task_id} complete. No anomalies detected.")

        except Exception as e:
            print(f"!!! Analysis for task {task_id} FAILED: {e}")
            task_db = Task.query.get(task_id)
            if task_db:
                task_db.status = 'error'
                task_db.progress = 0
                db.session.commit()

def save_incident_clips(video_path, anomaly_frame, fps, app):
    """Saves video clips using temporary image frames and FFmpeg."""
    base_filename = os.path.splitext(os.path.basename(video_path))[0]
    timestamp_str = datetime.now().strftime("%Y%m%d%H%M%S")
    
    thumb_fname = f"{base_filename}_{timestamp_str}_thumb.jpg"
    orig_clip_fname = f"{base_filename}_{timestamp_str}_orig.mp4"
    anno_clip_fname = f"{base_filename}_{timestamp_str}_anno.mp4"

    # Get processed data folder from settings or fallback to config
    processed_folder_setting = SystemSettings.query.filter_by(key='processed_data_folder').first()
    if processed_folder_setting:
        processed_folder = processed_folder_setting.value
    else:
        processed_folder = app.config['PROCESSED_DATA_FOLDER']
    
    # Ensure directory exists
    os.makedirs(processed_folder, exist_ok=True)
    
    thumb_path = os.path.join(processed_folder, thumb_fname)
    orig_clip_path = os.path.join(processed_folder, orig_clip_fname)
    anno_clip_path = os.path.join(processed_folder, anno_clip_fname)

    # Create unique temp directory using microseconds and process ID to avoid collisions
    import uuid
    unique_id = str(uuid.uuid4())[:8]
    temp_frame_folder = os.path.join(processed_folder, f"temp_clip_{timestamp_str}_{unique_id}")
    os.makedirs(temp_frame_folder, exist_ok=True)
    
    cap = cv2.VideoCapture(video_path)
    start_frame = max(0, int(anomaly_frame - (fps * 5)))
    end_frame = min(int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), int(anomaly_frame + (fps * 2)))
    cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)
    
    current_frame = start_frame
    frame_index = 0  # Sequential index for FFmpeg
    thumbnail_saved = False
    
    while current_frame <= end_frame:
        ret, frame = cap.read()
        if not ret: break
        
        # Use sequential frame numbering for FFmpeg compatibility
        frame_filename_orig = os.path.join(temp_frame_folder, f"orig_{frame_index:06d}.png")
        cv2.imwrite(frame_filename_orig, frame)
        
        results = pose_estimator.estimate_pose(frame)
        annotated_frame = results.plot()
        frame_filename_anno = os.path.join(temp_frame_folder, f"anno_{frame_index:06d}.png")
        cv2.imwrite(frame_filename_anno, annotated_frame)
        
        if current_frame == anomaly_frame and not thumbnail_saved:
            cv2.imwrite(thumb_path, annotated_frame)
            thumbnail_saved = True
        current_frame += 1
        frame_index += 1
    cap.release()
    
    
    success = False
    try:
        # Verify frames exist before running FFmpeg
        frame_files = [f for f in os.listdir(temp_frame_folder) if f.startswith('orig_') and f.endswith('.png')]
        if not frame_files:
            raise Exception("No frame files found for FFmpeg processing")
        
        print(f"Found {len(frame_files)} frames to process with FFmpeg")
        
        # Use absolute paths for input to be safe
        input_pattern_orig = os.path.join(temp_frame_folder, 'orig_%06d.png')
        input_pattern_anno = os.path.join(temp_frame_folder, 'anno_%06d.png')
        
        # Run original clip creation
        orig_cmd = ['ffmpeg', '-y', '-start_number', '0', '-framerate', str(fps), '-i', input_pattern_orig, '-c:v', 'libx264', '-pix_fmt', 'yuv420p', orig_clip_path]
        print(f"Running FFmpeg command: {' '.join(orig_cmd)}")
        result = subprocess.run(orig_cmd, check=True, capture_output=True, text=True)
        
        # Run annotated clip creation  
        anno_cmd = ['ffmpeg', '-y', '-start_number', '0', '-framerate', str(fps), '-i', input_pattern_anno, '-c:v', 'libx264', '-pix_fmt', 'yuv420p', anno_clip_path]
        print(f"Running FFmpeg command: {' '.join(anno_cmd)}")
        result = subprocess.run(anno_cmd, check=True, capture_output=True, text=True)
        
        success = True
        print("FFmpeg processing completed successfully")
        
    except subprocess.CalledProcessError as e:
        print(f"FFmpeg command failed with exit code {e.returncode}")
        print(f"Command: {' '.join(e.cmd)}")
        print(f"STDOUT: {e.stdout}")
        print(f"STDERR: {e.stderr}")
        raise Exception(f"FFmpeg processing failed: {e.stderr}")
    except Exception as e:
        print(f"Error during video processing: {e}")
        raise
    finally:
        # Only clean up if we're done (whether success or failure)
        if os.path.exists(temp_frame_folder):
            print(f"Cleaning up temporary directory: {temp_frame_folder}")
            shutil.rmtree(temp_frame_folder)
    
    new_incident = Incident(
        timestamp=datetime.utcnow(),
        camera_id="CAM-02-UPLOADED",
        tracker_id=f"person_{int(time.time()) % 1000}",
        original_clip_path=orig_clip_fname,
        annotated_clip_path=anno_clip_fname,
        thumbnail_path=thumb_fname
    )
    db.session.add(new_incident)
    db.session.commit()
    return new_incident