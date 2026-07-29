# backend/tests/test_api_auth.py
"""Access control on every route.

Written because most of the API had none. The incident list, the clip and
thumbnail files, the dashboard, the task status endpoint and the camera
configuration - including RTSP URLs with embedded credentials - were all
readable without a session, and the camera list was writable. The frontend's
ProtectedRoute is client-side only and never protected any of it.

Each route below is asserted to reject anonymous callers. Adding a route without
adding it here is the mistake this file exists to catch.
"""
import json

import pytest

# (method, path, json_body) for every route that must require a session.
PROTECTED_ROUTES = [
    ('GET', '/api/incidents', None),
    ('GET', '/api/incidents/1', None),
    ('GET', '/api/incidents/review-stats', None),
    ('POST', '/api/incidents/1/review', {'outcome': 'confirmed'}),
    ('GET', '/api/cameras', None),
    ('POST', '/api/cameras', []),
    ('GET', '/api/dashboard/stats', None),
    ('GET', '/api/task_status/some-task-id', None),
    ('POST', '/api/upload', None),
    ('GET', '/api/settings', None),
    ('POST', '/api/settings', {}),
    ('GET', '/api/settings/disk-usage', None),
    ('GET', '/api/auth/users', None),
    ('POST', '/api/auth/create_user', {'username': 'x', 'password': 'y'}),
    ('PUT', '/api/auth/users/1', {'username': 'x'}),
    ('DELETE', '/api/auth/users/1', None),
    ('GET', '/processed/anything.mp4', None),
    ('GET', '/api/stream/SOME-CAM', None),
]


@pytest.mark.parametrize('method,path,body', PROTECTED_ROUTES)
def test_anonymous_access_is_rejected(client, method, path, body):
    response = client.open(path, method=method, json=body)
    assert response.status_code == 401, (
        f"{method} {path} returned {response.status_code} to an anonymous "
        f"caller; expected 401"
    )


def test_login_rejects_bad_password(client, users):
    response = client.post('/api/auth/login', json={
        'username': users['admin']['username'], 'password': 'wrong',
    })
    assert response.status_code == 401


def test_login_succeeds_and_reports_status(client, users):
    assert client.post('/api/auth/login', json=users['admin']).status_code == 200

    status = client.get('/api/auth/status')
    assert status.status_code == 200
    assert status.get_json()['is_logged_in'] is True
    assert status.get_json()['user']['role'] == 'admin'


def test_investigator_cannot_write_cameras(investigator_client):
    """Camera config decides which streams the system connects to."""
    response = investigator_client.post('/api/cameras', json=[
        {'id': 'CAM1', 'rtsp_url': 'rtsp://user:secret@10.0.0.5/live'},
    ])
    assert response.status_code == 403


def test_admin_can_write_cameras(admin_client):
    response = admin_client.post('/api/cameras', json=[
        {'id': 'CAM1', 'rtsp_url': 'rtsp://user:secret@10.0.0.5/live'},
    ])
    assert response.status_code == 200


def test_investigator_sees_redacted_credentials(app, admin_client, client, users):
    """RTSP credentials must not reach a non-admin."""
    with open(app.config['CAMERAS_FILE'], 'w') as f:
        json.dump([{'id': 'CAM1', 'rtsp_url': 'rtsp://admin:admin123@10.0.0.50/live/main'}], f)

    admin_view = admin_client.get('/api/cameras').get_json()
    assert admin_view[0]['rtsp_url'] == 'rtsp://admin:admin123@10.0.0.50/live/main'

    admin_client.post('/api/auth/logout')
    assert client.post('/api/auth/login', json=users['investigator']).status_code == 200

    inv_view = client.get('/api/cameras').get_json()
    assert 'admin123' not in json.dumps(inv_view)
    assert inv_view[0]['rtsp_url'] == 'rtsp://***:***@10.0.0.50/live/main'


def test_camera_id_is_validated(admin_client):
    """camera_id reaches the filesystem and the stream URL path."""
    for bad_id in ['../escape', 'has space', 'semi;colon', '', 'x' * 51]:
        response = admin_client.post('/api/cameras', json=[
            {'id': bad_id, 'rtsp_url': 'rtsp://host/live'},
        ])
        assert response.status_code == 400, f"accepted invalid camera id {bad_id!r}"


def test_duplicate_camera_ids_rejected(admin_client):
    response = admin_client.post('/api/cameras', json=[
        {'id': 'CAM1', 'rtsp_url': 'rtsp://host/a'},
        {'id': 'CAM1', 'rtsp_url': 'rtsp://host/b'},
    ])
    assert response.status_code == 400


def test_redacted_url_is_not_written_back(admin_client):
    """Echoing a redacted list back must not destroy the real credentials."""
    response = admin_client.post('/api/cameras', json=[
        {'id': 'CAM1', 'rtsp_url': 'rtsp://***:***@10.0.0.50/live'},
    ])
    assert response.status_code == 400


def test_admin_cannot_delete_own_account(admin_client, app):
    from vigilens_core.database.models import User
    with app.app_context():
        admin_id = User.query.filter_by(username='test-admin').first().id

    assert admin_client.delete(f'/api/auth/users/{admin_id}').status_code == 400


def test_admin_cannot_change_own_role(admin_client, app):
    from vigilens_core.database.models import User
    with app.app_context():
        admin_id = User.query.filter_by(username='test-admin').first().id

    response = admin_client.put(f'/api/auth/users/{admin_id}',
                                json={'role': 'investigator'})
    assert response.status_code == 400


def test_upload_rejects_disallowed_extension(admin_client):
    from io import BytesIO
    response = admin_client.post('/api/upload', data={
        'video': (BytesIO(b'not a video'), 'payload.exe'),
    }, content_type='multipart/form-data')
    assert response.status_code == 400
    assert 'Unsupported file type' in response.get_json()['error']
