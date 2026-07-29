# backend/vigilens_core/api/video_routes.py
import os
import threading
import uuid

from flask import Blueprint, current_app, jsonify, request, url_for
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename

from ..database.models import Incident, ReviewOutcome, SystemSettings, Task, db, utc_now
from ..processing.video_processor import analyze_video

api_bp = Blueprint('api', __name__)

ALLOWED_VIDEO_EXTENSIONS = {'.mp4', '.avi', '.mov', '.mkv', '.webm', '.m4v', '.mpg', '.mpeg'}


@api_bp.route('/upload', methods=['POST'])
@login_required
def upload_video():
    if 'video' not in request.files:
        return jsonify({'error': 'No video part'}), 400
    file = request.files['video']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400

    filename = secure_filename(file.filename)
    if not filename:
        return jsonify({'error': 'Unusable filename'}), 400

    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_VIDEO_EXTENSIONS:
        return jsonify({
            'error': f'Unsupported file type {ext!r}. Allowed: '
                     f'{", ".join(sorted(ALLOWED_VIDEO_EXTENSIONS))}'
        }), 400

    task_id = str(uuid.uuid4())
    new_task = Task(id=task_id, status='pending')
    db.session.add(new_task)
    db.session.commit()

    upload_folder_setting = SystemSettings.query.filter_by(key='upload_folder').first()
    if upload_folder_setting:
        upload_folder = upload_folder_setting.value
    else:
        upload_folder = current_app.config['UPLOAD_FOLDER']

    os.makedirs(upload_folder, exist_ok=True)

    # Prefix with the task id so two uploads of the same filename cannot
    # overwrite each other mid-analysis.
    save_path = os.path.join(upload_folder, f"{task_id}_{filename}")
    file.save(save_path)

    app_context = current_app.app_context()
    analysis_thread = threading.Thread(
        target=analyze_video,
        args=(save_path, task_id, app_context),
        daemon=True,
    )
    analysis_thread.start()

    return jsonify({'message': 'Upload successful. Analysis started.', 'task_id': task_id}), 202


@api_bp.route('/incidents', methods=['GET'])
@login_required
def get_all_incidents():
    incidents = Incident.query.order_by(Incident.timestamp.desc()).all()
    incidents_data = []
    for incident in incidents:
        incident_dict = incident.to_dict()
        incident_dict['thumbnail_url'] = url_for('processed_file', filename=incident.thumbnail_path)
        incidents_data.append(incident_dict)
    return jsonify(incidents_data)


@api_bp.route('/incidents/<int:id>', methods=['GET'])
@login_required
def get_single_incident(id):
    incident = Incident.query.get_or_404(id)
    incident_dict = incident.to_dict()
    incident_dict['original_clip_url'] = url_for('processed_file', filename=incident.original_clip_path)
    incident_dict['annotated_clip_url'] = url_for('processed_file', filename=incident.annotated_clip_path)
    incident_dict['thumbnail_url'] = url_for('processed_file', filename=incident.thumbnail_path)
    return jsonify(incident_dict)


@api_bp.route('/incidents/<int:id>/review', methods=['POST'])
@login_required
def review_incident(id):
    """Record an operator's verdict on a flagged incident.

    The detector scores pose novelty, which is not the same as theft, so an
    incident is a prompt for a human to look - never a conclusion. Logging the
    verdict is also the only way the deployed false-positive rate can be
    measured; see docs/EVALUATION.md.
    """
    data = request.get_json(silent=True) or {}
    outcome_str = data.get('outcome')

    try:
        outcome = ReviewOutcome(outcome_str)
    except ValueError:
        return jsonify({
            'message': 'Invalid outcome. Expected one of: '
                       + ', '.join(o.value for o in ReviewOutcome)
        }), 400

    incident = Incident.query.get_or_404(id)
    incident.reviewed = True
    incident.review_outcome = outcome
    incident.reviewed_by = current_user.id
    incident.reviewed_at = utc_now()
    db.session.commit()

    return jsonify({'message': 'Review recorded', 'incident': incident.to_dict()})


@api_bp.route('/incidents/review-stats', methods=['GET'])
@login_required
def review_stats():
    """Aggregate reviewed incidents into a measured false-positive rate.

    This reports only what operators have actually adjudicated. Unreviewed
    incidents are counted separately and never assumed correct.
    """
    from sqlalchemy import func

    counts = dict(
        db.session.query(Incident.review_outcome, func.count(Incident.id))
        .group_by(Incident.review_outcome).all()
    )

    confirmed = counts.get(ReviewOutcome.CONFIRMED, 0)
    false_positives = counts.get(ReviewOutcome.FALSE_POSITIVE, 0)
    inconclusive = counts.get(ReviewOutcome.INCONCLUSIVE, 0)
    unreviewed = counts.get(None, 0)

    adjudicated = confirmed + false_positives
    return jsonify({
        'confirmed': confirmed,
        'false_positive': false_positives,
        'inconclusive': inconclusive,
        'unreviewed': unreviewed,
        # None rather than 0 when nothing has been adjudicated: an unmeasured
        # rate must not render as a good one.
        'false_positive_rate': (false_positives / adjudicated) if adjudicated else None,
        'precision': (confirmed / adjudicated) if adjudicated else None,
        'adjudicated_count': adjudicated,
    })
