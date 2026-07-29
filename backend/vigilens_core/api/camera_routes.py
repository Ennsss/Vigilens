# backend/vigilens_core/api/camera_routes.py
import json
import os
import re

from flask import Blueprint, current_app, jsonify, request
from flask_login import login_required

from ..database.models import Role
from .auth_routes import role_required

camera_bp = Blueprint('camera_api', __name__)

# rtsp://user:password@host/path -> rtsp://***:***@host/path
_CREDENTIALS_RE = re.compile(r'(?<=://)([^:/@]+):([^@/]+)(?=@)')


def _cameras_path():
    """Resolve cameras.json inside a request context."""
    configured = current_app.config.get('CAMERAS_FILE')
    if configured:
        return configured
    return os.path.join(current_app.root_path, '..', 'cameras.json')


def _redact(url):
    """Mask credentials embedded in a stream URL."""
    if not isinstance(url, str):
        return url
    return _CREDENTIALS_RE.sub('***:***', url)


def _load_cameras():
    try:
        with open(_cameras_path()) as f:
            return json.load(f)
    except FileNotFoundError:
        return []


@camera_bp.route('/cameras', methods=['GET'])
@login_required
def get_cameras():
    """Return the configured cameras.

    RTSP URLs routinely carry credentials, so only admins see them in full.
    Investigators get a redacted list, which is all the UI needs to render.
    """
    try:
        cameras = _load_cameras()
    except json.JSONDecodeError:
        return jsonify({"error": "Invalid JSON format in cameras.json"}), 500

    from flask_login import current_user
    if current_user.role == Role.ADMIN:
        return jsonify(cameras)

    return jsonify([
        {**cam, 'rtsp_url': _redact(cam.get('rtsp_url'))}
        for cam in cameras
    ])


@camera_bp.route('/cameras', methods=['POST'])
@login_required
@role_required(Role.ADMIN)
def update_cameras():
    """Overwrite cameras.json with a new list. Admins only.

    This decides which streams the system connects out to and spawns worker
    processes for, so it is not something an investigator account may change.
    """
    new_cameras = request.get_json()
    if not isinstance(new_cameras, list):
        return jsonify({"error": "Invalid data format. Expected a list of cameras."}), 400

    for cam in new_cameras:
        if not isinstance(cam, dict) or 'id' not in cam or 'rtsp_url' not in cam:
            return jsonify({"error": "Each camera needs an 'id' and an 'rtsp_url'."}), 400
        # camera_id reaches the filesystem via clip filenames and the stream
        # URL path, so keep it to a safe character set.
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,50}', str(cam['id'])):
            return jsonify({
                "error": f"Invalid camera id {cam['id']!r}: use letters, digits, "
                         "hyphens and underscores only (max 50 chars)."
            }), 400

    ids = [cam['id'] for cam in new_cameras]
    if len(ids) != len(set(ids)):
        return jsonify({"error": "Camera ids must be unique."}), 400

    # A redacted URL means the client is echoing back a list it was never
    # given the real credentials for; writing it would destroy them.
    for cam in new_cameras:
        if '***:***@' in str(cam['rtsp_url']):
            return jsonify({
                "error": f"Camera {cam['id']!r} was submitted with a redacted URL. "
                         "Re-enter the full stream URL."
            }), 400

    try:
        with open(_cameras_path(), 'w') as f:
            json.dump(new_cameras, f, indent=2)

        return jsonify({
            "message": "Cameras updated successfully. Please restart the backend "
                       "workers for changes to apply."
        }), 200
    except Exception as e:
        return jsonify({"error": f"Failed to write to cameras.json: {e}"}), 500
