# backend/vigilens_core/database/models.py
import enum
from datetime import datetime, timezone

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

# Create a SQLAlchemy instance. We will initialize it later in our app factory.
db = SQLAlchemy()


def utc_now():
    """Timezone-aware UTC now. datetime.utcnow() is deprecated from 3.12."""
    return datetime.now(timezone.utc)


def iso_utc(value):
    """Serialize a datetime as ISO-8601 UTC.

    Rows written before this project became timezone-aware are naive but were
    always stored in UTC, so they are tagged rather than converted.
    """
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z')


class Role(enum.Enum):
    ADMIN = 'admin'
    INVESTIGATOR = 'investigator'


class ReviewOutcome(enum.Enum):
    """An operator's verdict on a flagged incident.

    The detector reports pose-sequence novelty, which is not the same thing as
    theft. These verdicts are what make the real false-positive rate
    measurable instead of merely asserted - see docs/EVALUATION.md.
    """
    CONFIRMED = 'confirmed'        # genuine suspicious activity
    FALSE_POSITIVE = 'false_positive'  # nothing of concern happened
    INCONCLUSIVE = 'inconclusive'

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
    timestamp = db.Column(db.DateTime, nullable=False, default=utc_now)

    # Identifier for the camera that captured the footage.
    camera_id = db.Column(db.String(50), nullable=False, default='Camera 1')

    # ByteTrack's persistent id for the person this window belonged to. Every
    # pose in the flagged window came from this one track.
    tracker_id = db.Column(db.String(50), nullable=True)

    # --- Detection provenance ---
    # The reconstruction error that triggered this incident, and the threshold
    # in force at the time. Storing both means a later threshold change can be
    # replayed against history instead of invalidating it.
    anomaly_score = db.Column(db.Float, nullable=True)
    threshold = db.Column(db.Float, nullable=True)

    # --- Human review ---
    # No incident is a finding until a person says so.
    reviewed = db.Column(db.Boolean, nullable=False, default=False)
    review_outcome = db.Column(db.Enum(ReviewOutcome), nullable=True)
    reviewed_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)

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
            'timestamp': iso_utc(self.timestamp),
            'camera_id': self.camera_id,
            'tracker_id': self.tracker_id,
            'anomaly_score': self.anomaly_score,
            'threshold': self.threshold,
            'reviewed': bool(self.reviewed),
            'review_outcome': self.review_outcome.value if self.review_outcome else None,
            'reviewed_by': self.reviewed_by,
            'reviewed_at': iso_utc(self.reviewed_at),
            # These paths will be converted to full URLs by the API
            'original_clip_path': self.original_clip_path,
            'annotated_clip_path': self.annotated_clip_path,
            'thumbnail_path': self.thumbnail_path,
        }
    

class Task(db.Model):
    """Represents a video analysis task in the system."""
    id = db.Column(db.String(36), primary_key=True)
    status = db.Column(db.String(20), nullable=False, default='pending')
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    
    # --- NEW COLUMN ---
    progress = db.Column(db.Integer, nullable=False, default=0)

    incident_id = db.Column(db.Integer, db.ForeignKey('incident.id'), nullable=True)

    def to_dict(self):
        return {
            'id': self.id,
            'status': self.status,
            'created_at': iso_utc(self.created_at),
            'incident_id': self.incident_id,
            'progress': self.progress # <-- Include progress in the API response
        }


class SystemSettings(db.Model):
    """Represents system-wide configuration settings."""
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), unique=True, nullable=False)
    value = db.Column(db.Text, nullable=False)
    description = db.Column(db.Text, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)

    def to_dict(self):
        return {
            'id': self.id,
            'key': self.key,
            'value': self.value,
            'description': self.description,
            'updated_at': iso_utc(self.updated_at),
            'updated_by': self.updated_by
        }