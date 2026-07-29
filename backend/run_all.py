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
    # Loopback by default. This app serves incident footage; only bind it to a
    # routable interface once it is behind TLS and a reverse proxy.
    host = os.environ.get('APP_HOST', '127.0.0.1')
    port = int(os.environ.get('APP_PORT', '5000'))
    print(f"[Main Server] Listening on http://{host}:{port}")
    serve(app, host=host, port=port)

def start_stream_server():
    """
    Imports and runs the internal MJPEG relay.
    """
    print("[Stream Server] Starting...")
    from stream_server import app as stream_app # Import the app from stream_server.py
    # Always loopback: this relay has no authentication of its own. Browsers
    # reach live footage through the main app's /api/stream/<id> proxy, which
    # requires a session.
    host = os.environ.get('STREAM_HOST', '127.0.0.1')
    port = int(os.environ.get('STREAM_PORT', '8080'))
    stream_app.run(host=host, port=port, threaded=True)

def start_workers():
    """
    Monitors cameras.json and manages worker processes for each camera.
    """
    print("[Worker Manager] Starting...")
    backend_dir = os.path.dirname(os.path.abspath(__file__))
    running_workers = {}  # {camera_id: subprocess.Popen object}

    while True:
        try:
            # Ensure the current working directory is the backend directory
            os.chdir(backend_dir)
            with open("cameras.json", "r") as f:
                cameras = json.load(f)
            
            current_camera_ids = {camera['id'] for camera in cameras}
            running_camera_ids = set(running_workers.keys())

            # --- Terminate workers for removed cameras ---
            for cam_id in running_camera_ids - current_camera_ids:
                print(f"[Worker Manager] Camera '{cam_id}' removed. Terminating worker...")
                process = running_workers.pop(cam_id)
                process.terminate()
                process.wait() # Wait for process to terminate
                print(f"[Worker Manager] Worker for '{cam_id}' terminated.")

            # --- Start workers for new cameras ---
            for camera in cameras:
                cam_id = camera['id']
                if cam_id not in running_workers:
                    print(f"[Worker Manager] Found new camera '{cam_id}'. Launching worker...")
                    command = [sys.executable, "worker.py", camera['id'], camera['rtsp_url']]
                    process = subprocess.Popen(command, cwd=backend_dir)
                    running_workers[cam_id] = process
                    print(f"[Worker Manager] Worker for '{cam_id}' launched.")

        except FileNotFoundError:
            print("[Worker Manager] Warning: cameras.json not found. No workers will be managed.")
            # Terminate all running workers if file is removed
            for cam_id in list(running_workers.keys()):
                 process = running_workers.pop(cam_id)
                 process.terminate()
                 process.wait()
        except json.JSONDecodeError:
            print("[Worker Manager] Error reading cameras.json. Is it valid JSON?")
        except Exception as e:
            print(f"[Worker Manager] An unexpected error occurred: {e}")

        time.sleep(5) # Check for changes every 5 seconds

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