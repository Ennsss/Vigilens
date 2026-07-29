# backend/stream_server.py
"""Internal MJPEG relay between AI workers and the main web app.

This service is deliberately NOT reachable from outside the host. Live camera
footage is sensitive, and a browser cannot attach credentials to an <img> tag,
so authentication happens in the main Flask app instead: it exposes
/api/stream/<camera_id> behind @login_required and proxies from here. This
process only ever talks to localhost.
"""
import os
import time

import cv2
import numpy as np
from flask import Flask, Response, abort, jsonify, request

app = Flask(__name__)

# No CORS here by design. Nothing in a browser should reach this service
# directly; the authenticated proxy in the main app is the only consumer.

# Latest annotated frame per camera, written by workers, read by the proxy.
latest_frames = {}

LOCAL_ADDRS = ('127.0.0.1', '::1', 'localhost')

# Optional shared secret. Localhost is already required below; this is
# defence-in-depth for shared hosts where other local users exist.
STREAM_TOKEN = os.environ.get('STREAM_TOKEN')


def _require_local_caller():
    """Reject any caller that is not on this machine."""
    if request.remote_addr not in LOCAL_ADDRS:
        abort(403, description="stream server accepts localhost callers only")


def _require_token():
    if STREAM_TOKEN and request.headers.get('X-Stream-Token') != STREAM_TOKEN:
        abort(403, description="invalid stream token")


@app.route('/ping')
def ping():
    """Readiness probe.

    Workers poll this before they start pushing frames, so it has to exist.
    Without it the poll gets a 404 - which `requests` does not raise on - so
    workers would report the server "responsive" regardless of its real state.
    """
    return jsonify({'status': 'ok', 'cameras': sorted(latest_frames.keys())})


@app.route('/stream/<camera_id>')
def stream(camera_id):
    """Yield a camera's latest annotated frames as multipart JPEG."""
    _require_local_caller()

    def frame_generator():
        while True:
            frame = latest_frames.get(camera_id)
            if frame is None:
                time.sleep(0.01)
                continue

            ret, jpeg = cv2.imencode('.jpg', frame)
            if not ret:
                continue

            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + jpeg.tobytes() + b'\r\n')
            time.sleep(1 / 30)  # cap at ~30fps

    return Response(frame_generator(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')


@app.route('/upload_frame/<camera_id>', methods=['POST'])
def upload_frame(camera_id):
    """Receive one annotated frame from a worker."""
    _require_local_caller()
    _require_token()

    try:
        nparr = np.frombuffer(request.data, np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        if frame is None:
            return "Invalid image data", 400

        latest_frames[camera_id] = frame
        return "Frame received", 200
    except Exception as e:  # noqa: BLE001 - the relay must survive one bad frame
        return f"Error: {e}", 500


if __name__ == '__main__':
    # Loopback by default. Setting STREAM_HOST=0.0.0.0 publishes unauthenticated
    # live camera feeds to the whole network - don't.
    host = os.environ.get('STREAM_HOST', '127.0.0.1')
    port = int(os.environ.get('STREAM_PORT', '8080'))
    app.run(host=host, port=port, threaded=True)
