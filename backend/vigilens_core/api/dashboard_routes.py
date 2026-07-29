# backend/vigilens_core/api/dashboard_routes.py
import json
import os

from flask import Blueprint, current_app, jsonify
from flask_login import login_required
from sqlalchemy import func

from ..database.models import Incident, db

dashboard_bp = Blueprint('dashboard_api', __name__)

@dashboard_bp.route('/dashboard/stats', methods=['GET'])
@login_required
def get_dashboard_stats():
    """
    Calculates and returns key statistics for the dashboard overview.
    """
    try:
        # 1. Total number of incidents
        total_incidents = db.session.query(func.count(Incident.id)).scalar()

        # 2. Number of active cameras
        cameras_json_path = current_app.config.get('CAMERAS_FILE') or \
            os.path.join(current_app.root_path, '..', 'cameras.json')
        try:
            with open(cameras_json_path) as f:
                num_active_cameras = len(json.load(f))
        except (FileNotFoundError, json.JSONDecodeError):
            num_active_cameras = 0

        # 3. Incidents by camera
        incidents_by_camera = db.session.query(
            Incident.camera_id, func.count(Incident.id)
        ).group_by(Incident.camera_id).order_by(func.count(Incident.id).desc()).all()

        stats = {
            "total_incidents": total_incidents or 0,
            "active_cameras": num_active_cameras,
            "top_cameras": [{"id": cam_id, "count": count} for cam_id, count in incidents_by_camera[:3]] # Top 3
        }
        return jsonify(stats)
    except Exception as e:
        print(f"Error getting dashboard stats: {e}")
        return jsonify({"error": "Could not retrieve dashboard statistics"}), 500
