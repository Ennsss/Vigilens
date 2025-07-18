# backend/run_workers.py
import json
import multiprocessing
import time
import sys
import os
import subprocess # <-- IMPORT MOVED TO THE TOP

# Get the absolute path to the directory this script is in (the 'backend' folder)
BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))

def run_worker_process(command, working_dir):
    """
    A target function for multiprocessing that runs a command
    in a specific working directory.
    """
    # Now this function can see the 'subprocess' module
    subprocess.run(command, cwd=working_dir)

def launch_worker(camera_id, rtsp_url):
    """
    Function to configure and start a worker process.
    """
    print(f"[Manager] Launching worker for {camera_id}...")
    command = [sys.executable, "worker.py", camera_id, rtsp_url]
    
    process = multiprocessing.Process(
        target=run_worker_process, 
        args=(command, BACKEND_DIR)
    )
    process.start()
    return process

if __name__ == '__main__':
    try:
        with open("cameras.json", "r") as f:
            cameras = json.load(f)
    except FileNotFoundError:
        print("Error: cameras.json not found. Please create it.")
        sys.exit(1)

    if not cameras:
        print("Warning: cameras.json is empty. No workers to start.")
        sys.exit(0)

    print(f"[Manager] Found {len(cameras)} cameras to monitor.")
    processes = []
    
    for camera in cameras:
        p = launch_worker(camera['id'], camera['rtsp_url'])
        processes.append(p)
        time.sleep(2)

    print("[Manager] All workers have been launched.")
    print("[Manager] The manager will now wait for workers to complete (they run forever).")
    
    for p in processes:
        p.join()