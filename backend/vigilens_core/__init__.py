# backend/vigilens_core/__init__.py
import os

import requests
from flask import Flask, Response, current_app, jsonify, send_from_directory
from flask_cors import CORS
from flask_login import LoginManager, login_required

from config import Config

from .database.models import User, db

STREAM_SERVER_URL = os.environ.get('STREAM_SERVER_URL', 'http://127.0.0.1:8080')


def create_app(config_class=Config):
    static_folder_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'frontend', 'dist'))
    app = Flask(__name__, instance_relative_config=True, static_folder=static_folder_path, static_url_path='')
    app.config.from_object(config_class)

    # Explicit origins: with supports_credentials=True an unrestricted CORS
    # policy lets any site make authenticated requests on a logged-in
    # operator's behalf.
    CORS(app, supports_credentials=True, origins=app.config['CORS_ORIGINS'])

    db.init_app(app)

    login_manager = LoginManager()
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    @login_manager.unauthorized_handler
    def unauthorized():
        # This is a JSON API; without this Flask-Login redirects to a login
        # view that does not exist and the frontend sees an opaque 500.
        return jsonify({'message': 'Authentication required'}), 401

    with app.app_context():
        try:
            os.makedirs(app.instance_path)
        except OSError:
            pass
        config_class.init_app(app)

    @app.route("/processed/<path:filename>")
    @login_required
    def processed_file(filename):
        """Serve incident clips and thumbnails.

        These are recordings of identifiable people, so they require a session.
        send_from_directory rejects paths that escape the base directory.
        """
        return send_from_directory(current_app.config["PROCESSED_DATA_FOLDER"], filename)

    @app.route("/api/stream/<camera_id>")
    @login_required
    def camera_stream(camera_id):
        """Authenticated proxy for a live MJPEG camera feed.

        The relay in stream_server.py is bound to loopback and has no auth of
        its own, because a browser cannot attach credentials to an <img> tag.
        Session checking therefore happens here, and this is the only path by
        which live footage reaches a browser.
        """
        upstream = f"{STREAM_SERVER_URL}/stream/{camera_id}"
        try:
            r = requests.get(upstream, stream=True, timeout=10)
        except requests.exceptions.RequestException as e:
            return jsonify({'message': f'Stream server unreachable: {e}'}), 503

        if r.status_code != 200:
            r.close()
            return jsonify({'message': 'Stream unavailable'}), r.status_code

        content_type = r.headers.get(
            'Content-Type', 'multipart/x-mixed-replace; boundary=frame'
        )

        def relay():
            try:
                for chunk in r.iter_content(chunk_size=8192):
                    if chunk:
                        yield chunk
            finally:
                r.close()

        return Response(relay(), mimetype=content_type)

    from .api.auth_routes import auth_bp
    from .api.camera_routes import camera_bp
    from .api.dashboard_routes import dashboard_bp
    from .api.settings_routes import settings_bp
    from .api.task_routes import task_bp
    from .api.video_routes import api_bp

    app.register_blueprint(api_bp, url_prefix='/api')
    app.register_blueprint(camera_bp, url_prefix='/api')
    app.register_blueprint(dashboard_bp, url_prefix='/api')
    app.register_blueprint(task_bp, url_prefix='/api')
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(settings_bp, url_prefix='/api')

    @app.route('/', defaults={'path': ''})
    @app.route('/<path:path>')
    def serve_react_app(path):
        if path != "" and os.path.exists(os.path.join(app.static_folder, path)):
            return send_from_directory(app.static_folder, path)
        else:
            return send_from_directory(app.static_folder, 'index.html')

    with app.app_context():
        db.create_all()
        _apply_sqlite_column_additions()

        from .api.settings_routes import update_app_config_from_db
        update_app_config_from_db(app)

    return app


def _apply_sqlite_column_additions():
    """Add columns that db.create_all() cannot add to an existing table.

    create_all() only creates missing tables; it never ALTERs one that already
    exists. This project has no migration tool, so new nullable columns are
    added here idempotently to avoid silently breaking older databases.
    """
    from sqlalchemy import inspect, text

    if not db.engine.url.get_backend_name().startswith('sqlite'):
        return

    inspector = inspect(db.engine)
    if 'incident' not in inspector.get_table_names():
        return

    existing = {col['name'] for col in inspector.get_columns('incident')}
    additions = {
        'anomaly_score': 'FLOAT',
        'threshold': 'FLOAT',
        'reviewed': 'BOOLEAN DEFAULT 0',
        'review_outcome': 'VARCHAR(20)',
        'reviewed_by': 'INTEGER',
        'reviewed_at': 'DATETIME',
    }

    with db.engine.begin() as conn:
        for name, ddl in additions.items():
            if name not in existing:
                conn.execute(text(f'ALTER TABLE incident ADD COLUMN {name} {ddl}'))
