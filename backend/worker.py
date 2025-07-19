# backend/worker.py
import cv2
import time
import os
import sys
import requests
import pickle
import subprocess
import random # <-- Make sure random is imported
from datetime import datetime

sys.path.append(os.path.abspath(os.path.dirname(__file__)))

from vigilens_core.processing.pose_estimator import PoseEstimator
from vigilens_core.processing.anomaly_detector import AnomalyDetector

STREAMING_SERVER_URL = "http://127.0.0.1:8080"

def wait_for_stream_server(camera_id):
    # (This function is unchanged)
    max_retries = 5; retry_delay = 3
    for i in range(max_retries):
        try:
            response = requests.get(f"{STREAMING_SERVER_URL}/ping", timeout=2)
            print(f"[{camera_id}] Stream server is responsive (status: {response.status_code}).")
            return True
        except requests.exceptions.RequestException:
            print(f"[{camera_id}] Stream server not ready. Retrying... ({i+1}/{max_retries})")
            time.sleep(retry_delay)
    print(f"[{camera_id}] CRITICAL: Could not connect to stream server. Shutting down.")
    return False

def process_camera_feed(camera_id, stream_url):
    if not wait_for_stream_server(camera_id): return
    
    print(f"[{camera_id}] Starting to process feed from: {stream_url}")

    try:
        pose_estimator = PoseEstimator(); anomaly_detector = AnomalyDetector()
    except Exception as e: print(f"[{camera_id}] CRITICAL: Could not load AI models. Error: {e}"); return

    is_webcam = stream_url.isdigit()
    stream_source = int(stream_url) if is_webcam else stream_url
    
    last_incident_time = 0
    incident_cooldown = 30 # seconds

    while True:
        cap = cv2.VideoCapture(stream_source)
        if not cap.isOpened(): time.sleep(30); continue
        
        print(f"[{camera_id}] Connection successful. Monitoring continuously...")
        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        buffer_size = int(fps * 10)
        frames_buffer = []

        while True:
            ret, frame = cap.read()
            if not ret: break

            try:
                results = pose_estimator.estimate_pose(frame)
                annotated_frame = results.plot()

                frames_buffer.append((frame.copy(), annotated_frame.copy()))
                if len(frames_buffer) > buffer_size: frames_buffer.pop(0)

                _, img_encoded = cv2.imencode('.jpg', annotated_frame)
                try: requests.post(f"{STREAMING_SERVER_URL}/upload_frame/{camera_id}", data=img_encoded.tobytes(), timeout=0.5)
                except requests.exceptions.RequestException: pass

                # --- THIS IS THE CRITICAL FIX ---
                # 1. Get the array of all detected poses
                poses = results.keypoints.xyn.cpu().numpy()
                
                # 2. Check if the array is NOT empty before trying to access it
                keypoints = None
                if len(poses) > 0:
                    # If people were detected, get the keypoints for the first person
                    keypoints = poses[0]

                current_time = time.time()
                if (current_time - last_incident_time) > incident_cooldown:
                    # The anomaly detector will now only be called if keypoints were found
                    if keypoints is not None and anomaly_detector.predict(keypoints):
                        print(f"[{camera_id}] !!! ANOMALY DETECTED !!! Spawning clip saver process...")
                        last_incident_time = current_time
                        
                        data_to_save = {
                            'frames_buffer': list(frames_buffer),
                            'anomaly_frame_index': len(frames_buffer) - 1,
                            'fps': fps,
                            'camera_id': camera_id
                        }
                        
                        temp_data_file = f"temp_buffer_{camera_id}_{int(current_time)}.pkl"
                        with open(temp_data_file, 'wb') as f:
                            pickle.dump(data_to_save, f)
                        
                        command = [sys.executable, "save_clip.py", temp_data_file]
                        subprocess.Popen(command)

            except Exception as e:
                print(f"[{camera_id}] An error occurred during frame processing: {e}")
        cap.release()

if __name__ == '__main__':
    if len(sys.argv) != 3: print("Usage: python worker.py <camera_id> <stream_url>"); sys.exit(1)
    process_camera_feed(sys.argv[1], sys.argv[2])