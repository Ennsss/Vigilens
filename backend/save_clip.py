# backend/save_clip.py
import os
import sys
import cv2
import shutil
import pickle
import subprocess
import time
from datetime import datetime

sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from vigilens_core import create_app
from vigilens_core.database.models import db, Incident, SystemSettings
# We do NOT need the pose estimator here, it's inefficient.
# from vigilens_core.processing.pose_estimator import PoseEstimator

def save_live_incident(frames_buffer, anomaly_frame_index, fps, camera_id):
    print(f"[{camera_id}-SAVER] Process started. Saving incident clips...")
    
    app = create_app(); app_context = app.app_context(); app_context.push()

    # --- THIS BLOCK WAS MISSING. THIS IS THE FIX. ---
    base_filename = f"live_{camera_id.replace('-', '').lower()}"
    timestamp_str = datetime.now().strftime("%Y%m%d%H%M%S")
    
    thumb_fname = f"{base_filename}_{timestamp_str}_thumb.jpg"
    orig_clip_fname = f"{base_filename}_{timestamp_str}_orig.mp4"
    anno_clip_fname = f"{base_filename}_{timestamp_str}_anno.mp4"

    processed_folder = app.config['PROCESSED_DATA_FOLDER']
    thumb_path = os.path.join(processed_folder, thumb_fname)
    orig_clip_path = os.path.join(processed_folder, orig_clip_fname)
    anno_clip_path = os.path.join(processed_folder, anno_clip_fname)
    # --- END OF FIX ---

    # Create unique temp directory using UUID to avoid collisions
    import uuid
    unique_id = str(uuid.uuid4())[:8]
    temp_frame_folder = os.path.join(processed_folder, f"temp_clip_{timestamp_str}_{unique_id}")
    os.makedirs(temp_frame_folder, exist_ok=True)
    
    print(f"[{camera_id}-SAVER] Writing temporary frames...")

    for i, (original_frame, annotated_frame) in enumerate(frames_buffer):
        cv2.imwrite(os.path.join(temp_frame_folder, f"orig_{i:06d}.png"), original_frame)
        cv2.imwrite(os.path.join(temp_frame_folder, f"anno_{i:06d}.png"), annotated_frame)
        if i == anomaly_frame_index:
            cv2.imwrite(thumb_path, annotated_frame)
    
    print(f"[{camera_id}-SAVER] Stitching clips with FFmpeg...")
    
    success = False
    try:
        # Verify frames exist before running FFmpeg
        frame_files = [f for f in os.listdir(temp_frame_folder) if f.startswith('orig_') and f.endswith('.png')]
        if not frame_files:
            raise Exception("No frame files found for FFmpeg processing")
        
        print(f"[{camera_id}-SAVER] Found {len(frame_files)} frames to process with FFmpeg")
        
        # Run original clip creation
        orig_cmd = ['ffmpeg', '-y', '-start_number', '0', '-framerate', str(fps), '-i', os.path.join(temp_frame_folder, 'orig_%06d.png'), '-c:v', 'libx264', '-pix_fmt', 'yuv420p', orig_clip_path]
        print(f"[{camera_id}-SAVER] Running FFmpeg command: {' '.join(orig_cmd)}")
        result = subprocess.run(orig_cmd, check=True, capture_output=True, text=True)
        
        # Run annotated clip creation
        anno_cmd = ['ffmpeg', '-y', '-start_number', '0', '-framerate', str(fps), '-i', os.path.join(temp_frame_folder, 'anno_%06d.png'), '-c:v', 'libx264', '-pix_fmt', 'yuv420p', anno_clip_path]
        print(f"[{camera_id}-SAVER] Running FFmpeg command: {' '.join(anno_cmd)}")
        result = subprocess.run(anno_cmd, check=True, capture_output=True, text=True)
        
        success = True
        print(f"[{camera_id}-SAVER] FFmpeg processing completed successfully")
        
    except subprocess.CalledProcessError as e:
        print(f"[{camera_id}-SAVER] FFmpeg command failed with exit code {e.returncode}")
        print(f"[{camera_id}-SAVER] Command: {' '.join(e.cmd)}")
        print(f"[{camera_id}-SAVER] STDOUT: {e.stdout}")
        print(f"[{camera_id}-SAVER] STDERR: {e.stderr}")
        shutil.rmtree(temp_frame_folder)
        return
    except Exception as e:
        print(f"[{camera_id}-SAVER] Error during video processing: {e}")
        shutil.rmtree(temp_frame_folder)
        return

    print(f"[{camera_id}-SAVER] Cleaning up temporary frames...")
    shutil.rmtree(temp_frame_folder)

    new_incident = Incident(
        timestamp=datetime.utcnow(),
        camera_id=camera_id,
        tracker_id=f"live_{int(time.time()) % 1000}",
        original_clip_path=orig_clip_fname,
        annotated_clip_path=anno_clip_fname,
        thumbnail_path=thumb_fname
    )
    db.session.add(new_incident)
    db.session.commit()
    print(f"[{camera_id}-SAVER] Successfully added Incident #{new_incident.id} to DB. Exiting.")

if __name__ == '__main__':
    temp_data_file = sys.argv[1]
    with open(temp_data_file, 'rb') as f:
        data = pickle.load(f)
    os.remove(temp_data_file)
    save_live_incident(
        data['frames_buffer'],
        data['anomaly_frame_index'],
        data['fps'],
        data['camera_id']
    )