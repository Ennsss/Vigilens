# backend/tests/conftest.py
"""Shared fixtures.

Environment is set here, before anything imports `config`: Config resolves
SECRET_KEY at class-definition time, so it has to be in place first.
"""
import os
import sys

# backend/ on the path so `config` and `vigilens_core` import as they do in
# production.
BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

os.environ.setdefault('SECRET_KEY', 'test-key-not-used-in-production')
os.environ.setdefault('DATABASE_URL', 'sqlite:///:memory:')

import pytest  # noqa: E402


@pytest.fixture
def app(tmp_path):
    """A Flask app backed by a throwaway SQLite file and temp storage dirs."""
    from vigilens_core import create_app

    db_path = tmp_path / 'test.db'
    os.environ['DATABASE_URL'] = f'sqlite:///{db_path}'

    from config import Config

    class TestConfig(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = f'sqlite:///{db_path}'
        UPLOAD_FOLDER = str(tmp_path / 'uploads')
        PROCESSED_DATA_FOLDER = str(tmp_path / 'processed')
        CAMERAS_FILE = str(tmp_path / 'cameras.json')
        WTF_CSRF_ENABLED = False

    application = create_app(TestConfig)
    yield application

    from vigilens_core.database.models import db
    with application.app_context():
        db.session.remove()
        db.engine.dispose()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def users(app):
    """Create one admin and one investigator. Returns their credentials."""
    from vigilens_core.database.models import Role, User, db

    creds = {
        'admin': {'username': 'test-admin', 'password': 'admin-password-1234'},
        'investigator': {'username': 'test-inv', 'password': 'inv-password-1234'},
    }
    with app.app_context():
        for role_name, role in (('admin', Role.ADMIN), ('investigator', Role.INVESTIGATOR)):
            user = User(username=creds[role_name]['username'], role=role)
            user.set_password(creds[role_name]['password'])
            db.session.add(user)
        db.session.commit()
    return creds


def login(client, creds):
    return client.post('/api/auth/login', json={
        'username': creds['username'], 'password': creds['password'],
    })


@pytest.fixture
def admin_client(client, users):
    assert login(client, users['admin']).status_code == 200
    return client


@pytest.fixture
def investigator_client(client, users):
    assert login(client, users['investigator']).status_code == 200
    return client
