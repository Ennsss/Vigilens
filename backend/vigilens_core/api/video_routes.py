# backend/vigilens_core/api/video_routes.py
import os
import threading
import uuid # <-- Import for generating unique IDs
from flask import Blueprint, request, jsonify, current_app, url_for
from werkzeug.utils import secure_filename
from ..database.models import db, Incident, Task, SystemSettings # <-- Import SystemSettings
from ..processing.video_processor import analyze_video

api_bp = Blueprint('api', __name__)

@api_bp.route('/upload', methods=['POST'])
def upload_video():
    if 'video' not in request.files: return jsonify({'error': 'No video part'}), 400
    file = request.files['video']
    if file.filename == '': return jsonify({'error': 'No selected file'}), 400
    
    if file:
        # --- THIS IS THE NEW LOGIC ---
        # 1. Create a new task in the database
        task_id = str(uuid.uuid4())
        new_task = Task(id=task_id, status='pending')
        db.session.add(new_task)
        db.session.commit()

        # 2. Save the file and start the background thread, passing the task_id
        filename = secure_filename(file.filename)
        
        # Get upload folder from settings or fallback to config
        upload_folder_setting = SystemSettings.query.filter_by(key='upload_folder').first()
        if upload_folder_setting:
            upload_folder = upload_folder_setting.value
        else:
            upload_folder = current_app.config['UPLOAD_FOLDER']
        
        # Ensure directory exists
        os.makedirs(upload_folder, exist_ok=True)
        
        save_path = os.path.join(upload_folder, filename)
        file.save(save_path)
        
        app_context = current_app.app_context()
        analysis_thread = threading.Thread(
            target=analyze_video, 
            args=(save_path, task_id, app_context) # Pass task_id
        )
        analysis_thread.start()

        # 3. Return the task_id to the frontend
        return jsonify({'message': 'Upload successful. Analysis started.', 'task_id': task_id}), 202
    
    return jsonify({'error': 'File upload failed'}), 500

# (The /incidents and /incidents/<id> routes remain unchanged)
@api_bp.route('/incidents', methods=['GET'])
def get_all_incidents():
    # ... (code is the same)
    incidents = Incident.query.order_by(Incident.timestamp.desc()).all()
    incidents_data = []
    for incident in incidents:
        incident_dict = incident.to_dict()
        incident_dict['thumbnail_url'] = url_for('processed_file', filename=incident.thumbnail_path)
        incidents_data.append(incident_dict)
    return jsonify(incidents_data)

@api_bp.route('/incidents/<int:id>', methods=['GET'])
def get_single_incident(id):
    # ... (code is the same)
    incident = Incident.query.get_or_404(id)
    incident_dict = incident.to_dict()
    incident_dict['original_clip_url'] = url_for('processed_file', filename=incident.original_clip_path)
    incident_dict['annotated_clip_url'] = url_for('processed_file', filename=incident.annotated_clip_path)
    incident_dict['thumbnail_url'] = url_for('processed_file', filename=incident.thumbnail_path)
    return jsonify(incident_dict)