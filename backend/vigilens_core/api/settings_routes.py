# backend/vigilens_core/api/settings_routes.py
import os
import shutil
import tempfile

from flask import Blueprint, current_app, jsonify, request
from flask_login import current_user, login_required

from ..database.models import Role, SystemSettings, db

settings_bp = Blueprint('settings', __name__)


def _disk_space(path):
    """Return (available_bytes, total_bytes) for the filesystem holding path.

    Uses shutil.disk_usage rather than os.statvfs: statvfs does not exist on
    Windows, which is this project's primary platform, so every disk figure was
    silently None there - the failure swallowed by a bare except.
    """
    try:
        usage = shutil.disk_usage(path)
        return usage.free, usage.total
    except OSError:
        return None, None

@settings_bp.route('/settings', methods=['GET'])
@login_required
def get_settings():
    """Get system settings - All users can view storage settings"""
    settings = SystemSettings.query.all()
    settings_dict = {}

    for setting in settings:
        settings_dict[setting.key] = {
            'value': setting.value,
            'description': setting.description,
            'updated_at': setting.updated_at.isoformat() + 'Z'
        }

    # Include current default values if not set in database
    if 'processed_data_folder' not in settings_dict:
        settings_dict['processed_data_folder'] = {
            'value': current_app.config.get('PROCESSED_DATA_FOLDER', ''),
            'description': 'Directory where processed video clips, thumbnails, and incident data are stored',
            'updated_at': None
        }

    if 'upload_folder' not in settings_dict:
        settings_dict['upload_folder'] = {
            'value': current_app.config.get('UPLOAD_FOLDER', ''),
            'description': 'Directory where uploaded videos are temporarily stored during analysis',
            'updated_at': None
        }

    return jsonify(settings_dict)

@settings_bp.route('/settings', methods=['POST'])
@login_required
def update_settings():
    """Update system settings (Admin only)"""
    if current_user.role != Role.ADMIN:
        return jsonify({'error': 'Admin access required'}), 403

    data = request.get_json()

    if not data:
        return jsonify({'error': 'No data provided'}), 400

    updated_settings = []

    for key, value in data.items():
        if key in ['processed_data_folder', 'upload_folder']:
            # Validate that the path exists or can be created
            if not value or not isinstance(value, str):
                return jsonify({'error': f'Invalid path for {key}'}), 400

            # Try to create the directory if it doesn't exist
            try:
                os.makedirs(value, exist_ok=True)
                if not os.path.exists(value):
                    return jsonify({'error': f'Cannot access or create directory: {value}'}), 400
                if not os.access(value, os.W_OK):
                    return jsonify({'error': f'Directory is not writable: {value}'}), 400
            except Exception as e:
                return jsonify({'error': f'Invalid directory path {value}: {str(e)}'}), 400

            # Update or create setting in database
            setting = SystemSettings.query.filter_by(key=key).first()
            if setting:
                setting.value = value
                setting.updated_by = current_user.id
                setting.updated_at = db.func.now()
            else:
                descriptions = {
                    'processed_data_folder': 'Directory where processed video clips, thumbnails, and incident data are stored',
                    'upload_folder': 'Directory where uploaded videos are temporarily stored during analysis'
                }
                setting = SystemSettings(
                    key=key,
                    value=value,
                    description=descriptions.get(key, ''),
                    updated_by=current_user.id
                )
                db.session.add(setting)

            updated_settings.append(key)

    try:
        db.session.commit()
        return jsonify({
            'message': 'Settings updated successfully',
            'updated_settings': updated_settings
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Failed to save settings: {str(e)}'}), 500

@settings_bp.route('/settings/validate-path', methods=['POST'])
@login_required
def validate_path():
    """Validate if a directory path is accessible and writable"""
    if current_user.role != Role.ADMIN:
        return jsonify({'error': 'Admin access required'}), 403

    data = request.get_json()
    path = data.get('path')

    if not path:
        return jsonify({'valid': False, 'error': 'No path provided'}), 400

    try:
        # Check if path exists
        exists = os.path.exists(path)

        # Try to create if it doesn't exist
        if not exists:
            os.makedirs(path, exist_ok=True)

        # Check if writable
        writable = os.access(path, os.W_OK)

        # Check if readable
        readable = os.access(path, os.R_OK)

        # Get available space
        available_space, _ = _disk_space(path)
        available_space_gb = (
            round(available_space / (1024**3), 2) if available_space is not None else None
        )

        return jsonify({
            'valid': writable and readable,
            'exists': exists,
            'writable': writable,
            'readable': readable,
            'available_space_gb': available_space_gb,
            'absolute_path': os.path.abspath(path)
        })

    except Exception as e:
        return jsonify({
            'valid': False,
            'error': str(e)
        }), 400

@settings_bp.route('/storage/quick-setup', methods=['POST'])
@login_required
def quick_storage_setup():
    """Quick storage setup for investigators - creates sensible default paths"""
    data = request.get_json()
    # Default to the platform temp directory; '/tmp/...' was hardcoded, which is
    # not a valid path on the primary platform for this project.
    default_base = os.path.join(tempfile.gettempdir(), 'vigilens_data')
    base_path = data.get('base_path') or default_base

    try:
        # Create sensible subdirectories
        processed_path = os.path.join(base_path, 'processed_data')
        upload_path = os.path.join(base_path, 'uploads')

        # Create directories
        os.makedirs(processed_path, exist_ok=True)
        os.makedirs(upload_path, exist_ok=True)

        # Verify they're writable
        if not (os.access(processed_path, os.W_OK) and os.access(upload_path, os.W_OK)):
            return jsonify({'error': 'Cannot write to the specified directory'}), 400

        # For investigators, we'll suggest these paths but require admin approval for final setup
        return jsonify({
            'success': True,
            'processed_data_folder': processed_path,
            'upload_folder': upload_path,
            'message': 'Storage paths created successfully' if current_user.role == Role.ADMIN else 'Storage paths verified. Please contact your administrator to apply these settings.',
            'requires_admin_approval': current_user.role != Role.ADMIN
        })

    except Exception as e:
        return jsonify({'error': f'Failed to setup storage: {str(e)}'}), 500

@settings_bp.route('/settings/disk-usage', methods=['GET'])
@login_required
def get_disk_usage():
    """Get disk usage information for current data directories - All users can view"""
    try:
        processed_folder = get_setting_value('processed_data_folder') or current_app.config.get('PROCESSED_DATA_FOLDER')
        upload_folder = get_setting_value('upload_folder') or current_app.config.get('UPLOAD_FOLDER')

        usage_info = {}

        for folder_name, folder_path in [('processed_data', processed_folder), ('uploads', upload_folder)]:
            if folder_path and os.path.exists(folder_path):
                # Calculate folder size
                total_size = 0
                for dirpath, _dirnames, filenames in os.walk(folder_path):
                    for filename in filenames:
                        filepath = os.path.join(dirpath, filename)
                        try:
                            total_size += os.path.getsize(filepath)
                        except OSError:
                            pass

                # Get available space
                available_space, total_space = _disk_space(folder_path)

                usage_info[folder_name] = {
                    'path': folder_path,
                    'used_bytes': total_size,
                    'used_gb': round(total_size / (1024**3), 2),
                    'available_bytes': available_space,
                    'available_gb': round(available_space / (1024**3), 2) if available_space else None,
                    'total_bytes': total_space,
                    'total_gb': round(total_space / (1024**3), 2) if total_space else None
                }

        return jsonify(usage_info)

    except Exception as e:
        return jsonify({'error': str(e)}), 500

def get_setting_value(key):
    """Helper function to get a setting value from database"""
    setting = SystemSettings.query.filter_by(key=key).first()
    return setting.value if setting else None

def update_app_config_from_db(app):
    """Update Flask app configuration from database settings"""
    with app.app_context():
        processed_folder = get_setting_value('processed_data_folder')
        upload_folder = get_setting_value('upload_folder')

        if processed_folder:
            app.config['PROCESSED_DATA_FOLDER'] = processed_folder
            os.makedirs(processed_folder, exist_ok=True)

        if upload_folder:
            app.config['UPLOAD_FOLDER'] = upload_folder
            os.makedirs(upload_folder, exist_ok=True)
