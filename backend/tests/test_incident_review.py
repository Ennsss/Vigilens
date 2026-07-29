# backend/tests/test_incident_review.py
"""Incident provenance and the human review trail.

The detector reports pose-sequence novelty, not theft, so an incident is a
prompt for a person to look. These tests cover the record that makes the
deployed false-positive rate measurable instead of asserted.
"""
import pytest


@pytest.fixture
def incident(app):
    from vigilens_core.database.models import Incident, db

    with app.app_context():
        item = Incident(
            camera_id='CAM1',
            tracker_id='7',
            anomaly_score=0.0421,
            threshold=0.015,
            original_clip_path='o.mp4',
            annotated_clip_path='a.mp4',
            thumbnail_path='t.jpg',
        )
        db.session.add(item)
        db.session.commit()
        return item.id


def test_incident_records_score_and_threshold(admin_client, incident):
    """Both are stored so a later recalibration can replay history."""
    body = admin_client.get(f'/api/incidents/{incident}').get_json()
    assert body['anomaly_score'] == pytest.approx(0.0421)
    assert body['threshold'] == pytest.approx(0.015)
    assert body['tracker_id'] == '7'


def test_new_incident_starts_unreviewed(admin_client, incident):
    body = admin_client.get(f'/api/incidents/{incident}').get_json()
    assert body['reviewed'] is False
    assert body['review_outcome'] is None


def test_review_records_outcome_and_reviewer(admin_client, incident, app):
    response = admin_client.post(f'/api/incidents/{incident}/review',
                                 json={'outcome': 'false_positive'})
    assert response.status_code == 200

    body = response.get_json()['incident']
    assert body['reviewed'] is True
    assert body['review_outcome'] == 'false_positive'
    assert body['reviewed_by'] is not None
    assert body['reviewed_at'] is not None


def test_review_rejects_unknown_outcome(admin_client, incident):
    response = admin_client.post(f'/api/incidents/{incident}/review',
                                 json={'outcome': 'probably_fine'})
    assert response.status_code == 400


def test_review_rejects_missing_outcome(admin_client, incident):
    assert admin_client.post(f'/api/incidents/{incident}/review',
                             json={}).status_code == 400


def test_review_stats_report_none_when_nothing_adjudicated(admin_client, incident):
    """An unmeasured false-positive rate must not render as zero."""
    stats = admin_client.get('/api/incidents/review-stats').get_json()
    assert stats['adjudicated_count'] == 0
    assert stats['false_positive_rate'] is None
    assert stats['precision'] is None
    assert stats['unreviewed'] == 1


def test_review_stats_compute_rates(admin_client, app):
    from vigilens_core.database.models import Incident, db

    with app.app_context():
        for i in range(4):
            db.session.add(Incident(
                camera_id='CAM1', tracker_id=str(i),
                anomaly_score=0.02, threshold=0.015,
                original_clip_path=f'{i}o.mp4', annotated_clip_path=f'{i}a.mp4',
                thumbnail_path=f'{i}t.jpg',
            ))
        db.session.commit()
        ids = [row.id for row in Incident.query.all()]

    # One genuine, three false alarms.
    outcomes = ['confirmed', 'false_positive', 'false_positive', 'false_positive']
    for incident_id, outcome in zip(ids, outcomes, strict=True):
        assert admin_client.post(f'/api/incidents/{incident_id}/review',
                                 json={'outcome': outcome}).status_code == 200

    stats = admin_client.get('/api/incidents/review-stats').get_json()
    assert stats['adjudicated_count'] == 4
    assert stats['confirmed'] == 1
    assert stats['false_positive'] == 3
    assert stats['false_positive_rate'] == pytest.approx(0.75)
    assert stats['precision'] == pytest.approx(0.25)


def test_inconclusive_excluded_from_rates(admin_client, incident):
    admin_client.post(f'/api/incidents/{incident}/review',
                      json={'outcome': 'inconclusive'})

    stats = admin_client.get('/api/incidents/review-stats').get_json()
    assert stats['inconclusive'] == 1
    assert stats['adjudicated_count'] == 0
    assert stats['false_positive_rate'] is None


def test_timestamps_serialize_as_utc(admin_client, incident):
    body = admin_client.get(f'/api/incidents/{incident}').get_json()
    assert body['timestamp'].endswith('Z')
    assert '+00:00' not in body['timestamp']
