# backend/vigilens_core/api/task_routes.py
from flask import Blueprint, jsonify
from flask_login import login_required

from ..database.models import Task, db

task_bp = Blueprint('task_api', __name__)

@task_bp.route('/task_status/<task_id>', methods=['GET'])
@login_required
def get_task_status(task_id):
    """
    Checks the database and returns the current status of a given task.
    """
    task = db.session.get(Task, task_id)
    if not task:
        return jsonify({"error": "Task not found"}), 404

    return jsonify(task.to_dict())
