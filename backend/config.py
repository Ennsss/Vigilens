# backend/config.py
import os
import secrets

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


def _env_flag(name, default=False):
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in ('1', 'true', 'yes', 'on')


def _env_float(name, default):
    raw = os.environ.get(name)
    if raw is None or raw.strip() == '':
        return default
    return float(raw)


def _env_int(name, default):
    raw = os.environ.get(name)
    if raw is None or raw.strip() == '':
        return default
    return int(raw)


def _resolve_secret_key():
    """Resolve the Flask session key.

    There is deliberately no hardcoded fallback. A committed default key lets
    anyone forge session cookies against a default deployment, and this repo is
    public. In development we mint a random per-process key instead: sessions
    do not survive a restart, which is the correct trade for never shipping a
    known key.
    """
    key = os.environ.get('SECRET_KEY')
    if key:
        return key

    if _env_flag('VIGILENS_DEV'):
        return secrets.token_hex(32)

    raise RuntimeError(
        "SECRET_KEY is not set. Generate one with:\n"
        "    python -c \"import secrets; print(secrets.token_hex(32))\"\n"
        "then export it as SECRET_KEY. For local development instead set "
        "VIGILENS_DEV=1 to use an ephemeral random key."
    )


def _resolve_cors_origins():
    """Allowed browser origins for credentialed requests.

    Flask-CORS with supports_credentials=True and no origin list accepts
    credentialed requests from any site, so the origins are explicit here.
    """
    raw = os.environ.get('CORS_ORIGINS')
    if raw:
        return [origin.strip() for origin in raw.split(',') if origin.strip()]
    # Vite dev server defaults. Production serves the built frontend from the
    # same origin as the API, so it needs no entry here.
    return ['http://localhost:5173', 'http://127.0.0.1:5173']


class Config:
    SECRET_KEY = _resolve_secret_key()
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(BASE_DIR, 'instance', 'vigilens.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
    PROCESSED_DATA_FOLDER = os.path.join(BASE_DIR, 'processed_data')
    # Overridable so tests do not write to the developer's real camera list.
    CAMERAS_FILE = os.environ.get('CAMERAS_FILE') or os.path.join(BASE_DIR, 'cameras.json')
    CORS_ORIGINS = _resolve_cors_origins()

    # Cap uploads so an operator cannot exhaust the disk with one request.
    MAX_CONTENT_LENGTH = _env_int('MAX_UPLOAD_MB', 2048) * 1024 * 1024

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    # Set VIGILENS_HTTPS=1 behind TLS so session cookies are not sent in clear.
    SESSION_COOKIE_SECURE = _env_flag('VIGILENS_HTTPS')

    # --- Detection parameters -------------------------------------------------
    # Every one of these changes which events the system reports, so none of
    # them are buried in the detector class. See docs/EVALUATION.md for how to
    # choose ANOMALY_THRESHOLD against a labeled set rather than by feel.
    #
    # ANOMALY_THRESHOLD is the reconstruction-error cutoff. It has NOT been
    # calibrated against a labeled dataset; 0.015 is the value the project has
    # always used and its false-positive rate is unmeasured. Treat it as a
    # placeholder until scripts/evaluate.py has been run.
    ANOMALY_THRESHOLD = _env_float('ANOMALY_THRESHOLD', 0.015)

    # Number of consecutive sampled poses forming one detection window.
    SEG_LEN = _env_int('SEG_LEN', 12)

    # Run pose inference on every Nth frame. This must be identical for live
    # and uploaded video: the window covers SEG_LEN * FRAME_STRIDE source
    # frames, so a threshold calibrated at one stride is wrong at another.
    FRAME_STRIDE = _env_int('FRAME_STRIDE', 3)

    # Seconds to suppress repeat incidents for the same track.
    INCIDENT_COOLDOWN = _env_int('INCIDENT_COOLDOWN', 30)

    # Drop a track's pose buffer after it has been unseen this many windows.
    TRACK_TTL_WINDOWS = _env_int('TRACK_TTL_WINDOWS', 30)

    # Ceiling on incidents recorded from a single uploaded video. Clip encoding
    # is expensive, and a miscalibrated threshold on an hour of footage could
    # otherwise fill the disk. When the cap is hit it is logged and reported on
    # the task, never silently applied.
    MAX_INCIDENTS_PER_VIDEO = _env_int('MAX_INCIDENTS_PER_VIDEO', 20)

    @staticmethod
    def init_app(app):
        os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
        os.makedirs(app.config['PROCESSED_DATA_FOLDER'], exist_ok=True)
        os.makedirs(os.path.join(BASE_DIR, 'instance'), exist_ok=True)
