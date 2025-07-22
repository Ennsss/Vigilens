from flask import current_app
from vigilens_core import create_app
from vigilens_core.database.models import db, Incident, User, Role
from datetime import datetime
import os
from waitress import serve # <-- IMPORT WAITRESS

app = create_app()

@app.shell_context_processor
def make_shell_context():
    return {'db': db, 'Incident': Incident, 'User': User, 'Role': Role}

@app.cli.command("seed")
def seed_database():
    # This function remains the same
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
            timestamp=datetime.utcnow(),
            camera_id="CAM-01-SEED",
            tracker_id="person_seed_1",
            original_clip_path="original1.mp4",
            annotated_clip_path="annotated1.mp4",
            thumbnail_path="thumb1.jpg"
        )
        db.session.add(incident1)
        db.session.commit()
        print("Database seeded successfully!")

@app.cli.command("create-admin")
def create_admin():
    """Creates the default admin user."""
    print("Creating admin user...")
    with app.app_context():
        if User.query.filter_by(username='admin').first():
            print("Admin user already exists.")
            return
        
        admin_user = User(username='admin', role=Role.ADMIN)
        admin_user.set_password('admin') # You should change this in a real app
        db.session.add(admin_user)
        db.session.commit()
        print("Admin user created successfully with username 'admin' and password 'admin'.")


if __name__ == '__main__':
    # --- THIS IS THE CRUCIAL CHANGE ---
    # We are no longer using app.run().
    # We are now using Waitress, a production-ready server that
    # correctly handles video streaming.
    print("Starting server with Waitress on http://127.0.0.1:5000")
    serve(app, host='127.0.0.1', port=5000)