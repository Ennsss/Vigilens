# backend/vigilens_core/database/models.py
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
import enum

# Create a SQLAlchemy instance. We will initialize it later in our app factory.
db = SQLAlchemy()

class Role(enum.Enum):
    ADMIN = 'admin'
    INVESTIGATOR = 'investigator'

class User(db.Model, UserMixin):
    """Represents a user in the system."""
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.Enum(Role), nullable=False, default=Role.INVESTIGATOR)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'role': self.role.value
        }

class Incident(db.Model):
    """
    Represents a detected suspicious event in the database.
    Each attribute corresponds to a column in the 'incident' table.
    """
    id = db.Column(db.Integer, primary_key=True)
    
    # --- Event Details ---
    # The exact time the suspicious activity was flagged.
    timestamp = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    
    # Identifier for the camera that captured the footage.
    camera_id = db.Column(db.String(50), nullable=False, default='Camera 1')
    
    # A unique ID assigned to the person being tracked within a single video feed.
    tracker_id = db.Column(db.String(50), nullable=True)
    
    # --- Associated File Paths ---
    # We store relative paths to the files. The full path is constructed at runtime.
    
    # Path to the short video clip showing the original, unprocessed footage.
    original_clip_path = db.Column(db.String(255), nullable=False)
    
    # Path to the AI-annotated video clip (e.g., with pose skeletons).
    annotated_clip_path = db.Column(db.String(255), nullable=False)
    
    # Path to a single-frame image used as a preview on the dashboard.
    thumbnail_path = db.Column(db.String(255), nullable=False)

    def to_dict(self):
        """
        Serializes the Incident object into a dictionary so it can be easily
        converted to JSON and sent to the frontend.
        """
        # Note: The URLs are constructed in the API route, not here.
        return {
            'id': self.id,
            'timestamp': self.timestamp.isoformat() + 'Z', # Use ISO 8601 format
            'camera_id': self.camera_id,
            'tracker_id': self.tracker_id,
            # These paths will be converted to full URLs by the API
            'original_clip_path': self.original_clip_path,
            'annotated_clip_path': self.annotated_clip_path,
            'thumbnail_path': self.thumbnail_path,
        }
    

class Task(db.Model):
    """Represents a video analysis task in the system."""
    id = db.Column(db.String(36), primary_key=True)
    status = db.Column(db.String(20), nullable=False, default='pending')
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    
    # --- NEW COLUMN ---
    progress = db.Column(db.Integer, nullable=False, default=0)

    incident_id = db.Column(db.Integer, db.ForeignKey('incident.id'), nullable=True)

    def to_dict(self):
        return {
            'id': self.id,
            'status': self.status,
            'created_at': self.created_at.isoformat() + 'Z',
            'incident_id': self.incident_id,
            'progress': self.progress # <-- Include progress in the API response
        }


class SystemSettings(db.Model):
    """Represents system-wide configuration settings."""
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), unique=True, nullable=False)
    value = db.Column(db.Text, nullable=False)
    description = db.Column(db.Text, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)

    def to_dict(self):
        return {
            'id': self.id,
            'key': self.key,
            'value': self.value,
            'description': self.description,
            'updated_at': self.updated_at.isoformat() + 'Z',
            'updated_by': self.updated_by
        }