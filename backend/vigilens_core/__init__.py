# backend/vigilens_core/__init__.py
import os
from flask import Flask, send_from_directory, current_app
from flask_cors import CORS
from config import Config
from .database.models import db, User, SystemSettings
from flask_login import LoginManager

def create_app(config_class=Config):
    static_folder_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'frontend', 'dist'))
    app = Flask(__name__, instance_relative_config=True, static_folder=static_folder_path, static_url_path='')
    app.config.from_object(config_class)
    CORS(app, supports_credentials=True)
    db.init_app(app)

    login_manager = LoginManager()
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    with app.app_context():
        try: os.makedirs(app.instance_path)
        except OSError: pass
        config_class.init_app(app)

    @app.route("/processed/<path:filename>")
    def processed_file(filename):
        return send_from_directory(current_app.config["PROCESSED_DATA_FOLDER"], filename)

    from .api.video_routes import api_bp
    from .api.camera_routes import camera_bp
    from .api.dashboard_routes import dashboard_bp
    from .api.task_routes import task_bp # <-- IMPORT
    from .api.auth_routes import auth_bp
    from .api.settings_routes import settings_bp # <-- NEW IMPORT
    app.register_blueprint(api_bp, url_prefix='/api')
    app.register_blueprint(camera_bp, url_prefix='/api')
    app.register_blueprint(dashboard_bp, url_prefix='/api')
    app.register_blueprint(task_bp, url_prefix='/api') # <-- REGISTER
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(settings_bp, url_prefix='/api') # <-- NEW REGISTER

    @app.route('/', defaults={'path': ''})
    @app.route('/<path:path>')
    def serve_react_app(path):
        if path != "" and os.path.exists(os.path.join(app.static_folder, path)):
            return send_from_directory(app.static_folder, path)
        else:
            return send_from_directory(app.static_folder, 'index.html')

    with app.app_context():
        db.create_all()
        
        # Load settings from database and update app configuration
        from .api.settings_routes import update_app_config_from_db
        update_app_config_from_db(app)

    return app