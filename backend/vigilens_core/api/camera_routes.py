# backend/vigilens_core/api/camera_routes.py
import json
import os
from flask import Blueprint, request, jsonify, current_app

camera_bp = Blueprint('camera_api', __name__)

# The problematic line that used current_app has been REMOVED from here.

@camera_bp.route('/cameras', methods=['GET'])
def get_cameras():
    """Reads and returns the list of cameras from cameras.json."""
    # --- THIS IS THE FIX ---
    # We now calculate the path INSIDE the request context, where current_app is available.
    cameras_json_path = os.path.join(current_app.root_path, '..', 'cameras.json')
    
    try:
        with open(cameras_json_path, 'r') as f:
            cameras = json.load(f)
        return jsonify(cameras)
    except FileNotFoundError:
        return jsonify([])
    except json.JSONDecodeError:
        return jsonify({"error": "Invalid JSON format in cameras.json"}), 500

@camera_bp.route('/cameras', methods=['POST'])
def update_cameras():
    """Receives a full list of cameras and overwrites cameras.json."""
    # --- THIS IS THE FIX ---
    # We calculate the path here as well.
    cameras_json_path = os.path.join(current_app.root_path, '..', 'cameras.json')

    new_cameras = request.get_json()
    if not isinstance(new_cameras, list):
        return jsonify({"error": "Invalid data format. Expected a list of cameras."}), 400

    try:
        with open(cameras_json_path, 'w') as f:
            json.dump(new_cameras, f, indent=2)
        
        return jsonify({"message": "Cameras updated successfully. Please restart the backend workers for changes to apply."}), 200
    except Exception as e:
        return jsonify({"error": f"Failed to write to cameras.json: {e}"}), 500