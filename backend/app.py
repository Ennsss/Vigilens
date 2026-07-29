import os
import secrets

import click
from flask import current_app
from waitress import serve

from vigilens_core import create_app
from vigilens_core.database.models import Incident, Role, User, db, utc_now

app = create_app()


@app.shell_context_processor
def make_shell_context():
    return {'db': db, 'Incident': Incident, 'User': User, 'Role': Role}


@app.cli.command("seed")
def seed_database():
    """Insert one placeholder incident for UI development."""
    print("Seeding database with dummy incident data...")
    with app.app_context():
        processed_folder = current_app.config['PROCESSED_DATA_FOLDER']
        dummy_files = ["thumb1.jpg", "original1.mp4", "annotated1.mp4"]
        for fname in dummy_files:
            path = os.path.join(processed_folder, fname)
            if not os.path.exists(path):
                with open(path, 'w') as f:
                    f.write("dummy file")

        incident1 = Incident(
            timestamp=utc_now(),
            camera_id="CAM-01-SEED",
            tracker_id="seed-track-1",
            anomaly_score=0.0,
            threshold=current_app.config['ANOMALY_THRESHOLD'],
            original_clip_path="original1.mp4",
            annotated_clip_path="annotated1.mp4",
            thumbnail_path="thumb1.jpg"
        )
        db.session.add(incident1)
        db.session.commit()
        print("Database seeded successfully!")


@app.cli.command("create-admin")
@click.option('--username', default='admin', show_default=True,
              help="Username for the administrator account.")
def create_admin(username):
    """Create an administrator account with a strong random password.

    This deliberately does not accept a password on the command line and never
    sets a known default. A surveillance system reachable with admin/admin is
    not access-controlled in any meaningful sense. Supply
    VIGILENS_ADMIN_PASSWORD to choose the password non-interactively (useful in
    CI); otherwise one is generated and printed exactly once.
    """
    with app.app_context():
        if User.query.filter_by(username=username).first():
            print(f"User {username!r} already exists. No change made.")
            print("To reset the password, use the admin UI or delete the user first.")
            return

        password = os.environ.get('VIGILENS_ADMIN_PASSWORD')
        generated = password is None
        if generated:
            password = secrets.token_urlsafe(18)
        elif len(password) < 12:
            raise SystemExit(
                "VIGILENS_ADMIN_PASSWORD must be at least 12 characters."
            )

        admin_user = User(username=username, role=Role.ADMIN)
        admin_user.set_password(password)
        db.session.add(admin_user)
        db.session.commit()

        print(f"Admin user {username!r} created.")
        if generated:
            print("=" * 62)
            print(f"  Password: {password}")
            print("  This is shown once and is not recoverable. Store it now.")
            print("=" * 62)


if __name__ == '__main__':
    # Waitress rather than app.run(): it is a production WSGI server and
    # handles the long-lived streaming responses correctly.
    host = os.environ.get('APP_HOST', '127.0.0.1')
    port = int(os.environ.get('APP_PORT', '5000'))
    print(f"Starting server with Waitress on http://{host}:{port}")
    serve(app, host=host, port=port)
