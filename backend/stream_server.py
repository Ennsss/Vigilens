# backend/stream_server.py
from flask import Flask, Response, request, render_template_string
from flask_cors import CORS
import numpy as np
import cv2
import time

app = Flask(__name__)
CORS(app)

# A global dictionary to hold the latest frame for each camera
latest_frames = {}

@app.route('/stream/<camera_id>')
def stream(camera_id):
    """Generator function to stream JPEG frames."""
    def frame_generator():
        while True:
            # Wait until a frame is available for this camera
            while camera_id not in latest_frames or latest_frames[camera_id] is None:
                time.sleep(0.01)
                continue

            frame = latest_frames[camera_id]
            # Encode the frame as JPEG
            ret, jpeg = cv2.imencode('.jpg', frame)
            if not ret:
                continue
            
            # Yield the frame in the multipart format
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + jpeg.tobytes() + b'\r\n')
            time.sleep(1/30) # Limit to ~30fps

    return Response(frame_generator(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/upload_frame/<camera_id>', methods=['POST'])
def upload_frame(camera_id):
    """Endpoint for workers to send their latest annotated frame."""
    try:
        # Get the image data from the POST request
        nparr = np.frombuffer(request.data, np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if frame is not None:
            latest_frames[camera_id] = frame
            return "Frame received", 200
        else:
            return "Invalid image data", 400
    except Exception as e:
        return f"Error: {e}", 500

if __name__ == '__main__':
    # Run on a different port than the main app, e.g., 8080
    app.run(host='0.0.0.0', port=8080, threaded=True)