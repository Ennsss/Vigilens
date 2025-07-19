# backend/run_all.py
import multiprocessing
import sys
import os
import time
import json
import subprocess

# --- Add the project directory to the path to ensure all imports work ---
sys.path.append(os.path.abspath(os.path.dirname(__file__)))

def start_main_server():
    """
    Imports and runs the main Flask web app using Waitress.
    """
    print("[Main Server] Starting...")
    from waitress import serve
    from app import app  # Import the app object from your app.py
    serve(app, host='0.0.0.0', port=5000)

def start_stream_server():
    """
    Imports and runs the stream server Flask app.
    """
    print("[Stream Server] Starting...")
    from stream_server import app as stream_app # Import the app from stream_server.py
    stream_app.run(host='0.0.0.0', port=8080)

def start_workers():
    """
    Reads cameras.json and launches a worker process for each camera.
    This is the logic from our old run_workers.py.
    """
    print("[Worker Manager] Starting...")
    backend_dir = os.path.dirname(os.path.abspath(__file__))
    
    try:
        with open("cameras.json", "r") as f:
            cameras = json.load(f)
    except FileNotFoundError:
        print("[Worker Manager] Error: cameras.json not found.")
        return

    if not cameras:
        print("[Worker Manager] No cameras found in cameras.json.")
        return

    print(f"[Worker Manager] Found {len(cameras)} cameras. Launching workers...")
    
    for camera in cameras:
        command = [sys.executable, "worker.py", camera['id'], camera['rtsp_url']]
        # Use Popen for non-blocking start
        subprocess.Popen(command, cwd=backend_dir)
        time.sleep(2) # Stagger launches

    print("[Worker Manager] All workers launched.")

if __name__ == '__main__':
    # Use 'spawn' start method for better compatibility on Windows
    multiprocessing.set_start_method('spawn', force=True)

    print("[Master Control] Launching all VigiLens backend services...")

    # Define the processes to run
    processes = [
        multiprocessing.Process(target=start_main_server),
        multiprocessing.Process(target=start_stream_server),
        multiprocessing.Process(target=start_workers),
    ]

    # Start all processes
    for p in processes:
        p.start()

    print("[Master Control] All services are running.")
    print("[Master Control] Press CTRL+C to stop all services.")

    try:
        # Wait for all processes to complete (they run forever)
        for p in processes:
            p.join()
    except KeyboardInterrupt:
        print("\n[Master Control] CTRL+C detected. Terminating all services...")
        for p in processes:
            p.terminate() # Forcefully stop each process
            p.join() # Wait for it to clean up
        print("[Master Control] All services have been stopped.")