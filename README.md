# VigiLens

VigiLens flags unusual human movement in surveillance footage — live or
recorded — and presents the flagged segments to a human reviewer through a web
dashboard.

Developed as a Capstone for the BS Computer Science programme at Adamson
University.

> **Read this before deploying it anywhere.** VigiLens is a **pose-novelty
> detector**, not a shoplifting classifier. It scores how unlike its training
> data a person's movement is. Unusual movement is not wrongdoing, and the
> system's accuracy **has not been measured** — no precision, recall or
> false-positive rate exists for it yet. See [`MODEL_CARD.md`](MODEL_CARD.md)
> and [`docs/EVALUATION.md`](docs/EVALUATION.md). An incident is a prompt to
> look at footage, never a conclusion about what someone did.

---

## What it does

**Live monitoring**
- Connects to multiple webcams, IP cameras or RTSP streams simultaneously, one
  worker process per camera
- Tracks each person with ByteTrack and scores their pose sequence continuously
- Streams annotated feeds to the browser through an authenticated proxy
- Saves a clip, an annotated clip and a thumbnail for each incident

**Recorded footage**
- Upload a video for background analysis with live progress reporting
- Reports **every** anomaly in the file, each attributed to a tracked person

**Review**
- Dashboard of incidents with score, threshold, track id and video evidence
- Operators record a verdict per incident — confirmed, false positive, or
  inconclusive — which is what makes the real false-positive rate measurable
- Role-based access: `admin` and `investigator`

## How detection works

```
frame -> YOLOv11s-pose -> ByteTrack (identity)
      -> per-track window of 12 poses (spanning 36 source frames)
      -> GCAE tokenizer (graph convolution over the COCO-17 skeleton)
      -> Shopformer transformer reconstructs the tokens
      -> score = mean squared reconstruction error
      -> score > ANOMALY_THRESHOLD  =>  incident
```

Only normalized 2D keypoints reach the anomaly model. It never sees pixels,
faces or clothing.

Windows are built **per tracked person**. This matters: a window mixing two
people's poses makes the temporal model meaningless, and crowded scenes are the
normal case in retail.

## Performance

**Not yet measured.** There is no ROC curve, precision figure or false-positive
rate for this system, and the default threshold `ANOMALY_THRESHOLD = 0.015` was
never calibrated against a labeled dataset.

`backend/scripts/evaluate.py` is the harness that produces those numbers, and
[`docs/EVALUATION.md`](docs/EVALUATION.md) explains how to run it and how to
choose an operating point. Results belong in this section once they exist.

## Architecture

Four processes, coordinated by `backend/run_all.py`:

| Process | Port | Role |
|---|---|---|
| `app.py` (Waitress) | 5000 | REST API, serves the built frontend, proxies live streams |
| `stream_server.py` | 8080 | Internal MJPEG relay. **Loopback only, no auth of its own** |
| `worker.py` | — | One per camera: capture, track, score, dispatch clips |
| `save_clip.py` | — | Encodes an incident clip without blocking capture |

Live footage reaches a browser only through `GET /api/stream/<camera_id>` on the
main app, which requires a session. The relay is not exposed, because a browser
cannot attach credentials to an `<img>` tag and an unauthenticated MJPEG
endpoint would publish the cameras to anyone able to reach the port.

```
Camera -> worker (YOLOv11 + ByteTrack + scoring) -> relay :8080 (loopback)
                       |                                  |
                       v                                  v
              save_clip.py -> clips + DB        app :5000 /api/stream (auth) -> browser
```

**Stack.** Backend: Python 3.10+, Flask, Waitress, SQLAlchemy, SQLite, OpenCV,
PyTorch, Ultralytics YOLOv11, FFmpeg. Frontend: React 19, Vite, React Router,
Axios, Material-UI.

## Requirements

- Python 3.10+
- Node.js 20+
- **FFmpeg on `PATH`** — clip encoding fails without it (`ffmpeg -version`)
- 8 GB RAM minimum, 16 GB for multiple cameras. A CUDA GPU is optional but
  substantially faster.
- Model weights — see [`docs/MODELS.md`](docs/MODELS.md). They are **not** in
  this repository.

## Setup

```bash
git clone https://github.com/Ennsss/Vigilens.git
cd Vigilens
```

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Fetch the model weights into `backend/models/` per
[`docs/MODELS.md`](docs/MODELS.md).

Set a session key. **There is no default** — the app refuses to start without
one, because a committed fallback key in a public repository lets anyone forge
session cookies:

```bash
export SECRET_KEY=$(python -c "import secrets; print(secrets.token_hex(32))")
# For local development only, instead of the above:
#   export VIGILENS_DEV=1   # random per-process key; logins reset on restart
```

Create the administrator. A password is generated and printed once — there is no
default account:

```bash
flask --app app create-admin
```

Configure cameras:

```bash
cp cameras.example.json cameras.json   # then edit
```

`cameras.json` is untracked because RTSP URLs routinely embed credentials.

| Source | `rtsp_url` |
|---|---|
| Built-in webcam | `"0"` |
| USB camera | `"1"` |
| IP camera | `"rtsp://user:pass@192.168.1.100:554/stream1"` |
| HTTP stream | `"http://ip:port/stream"` |

Camera ids must match `[A-Za-z0-9_-]{1,50}` — they reach the filesystem through
clip filenames and the stream URL path.

### Frontend

```bash
cd frontend
npm ci
```

## Running

```bash
# Terminal 1
cd backend && python run_all.py     # API :5000, relay :8080 (loopback), workers

# Terminal 2
cd frontend && npm run dev          # :5173
```

Open <http://localhost:5173> and log in with the credentials `create-admin`
printed.

For production, build the frontend and let the backend serve it:

```bash
cd frontend && npm run build
cd ../backend && python run_all.py  # http://127.0.0.1:5000
```

Both services bind to `127.0.0.1` by default. Only expose them via a reverse
proxy terminating TLS, with `VIGILENS_HTTPS=1` set so session cookies carry the
`Secure` flag.

## Configuration

All optional except `SECRET_KEY`.

| Variable | Default | Purpose |
|---|---|---|
| `SECRET_KEY` | *(required)* | Flask session key. No fallback exists. |
| `VIGILENS_DEV` | off | Use an ephemeral random key instead of `SECRET_KEY` |
| `VIGILENS_HTTPS` | off | Mark session cookies `Secure` |
| `DATABASE_URL` | SQLite in `instance/` | SQLAlchemy URL |
| `CORS_ORIGINS` | `localhost:5173` | Comma-separated allowed origins |
| `ANOMALY_THRESHOLD` | `0.015` | Detection cutoff — **uncalibrated** |
| `SEG_LEN` | `12` | Poses per detection window |
| `FRAME_STRIDE` | `3` | Score every Nth frame. Identical live and offline. |
| `INCIDENT_COOLDOWN` | `30` | Seconds before the same track can fire again |
| `MAX_INCIDENTS_PER_VIDEO` | `20` | Cap per upload; logged when reached |
| `MAX_UPLOAD_MB` | `2048` | Upload size limit |
| `APP_HOST` / `APP_PORT` | `127.0.0.1` / `5000` | Main app bind |
| `STREAM_HOST` / `STREAM_PORT` | `127.0.0.1` / `8080` | Relay bind — keep on loopback |

Changing `SEG_LEN` or `FRAME_STRIDE` changes what a window covers, which
invalidates any calibrated threshold. Recalibrate after touching either.

## Development

```bash
cd backend
pip install -r requirements-dev.txt
pytest          # 74 tests; needs no model weights
ruff check .

cd ../frontend
npx eslint .
npm run build
```

Tests deliberately avoid the checkpoints: `create_app()` and the detector import
torch, OpenCV and Ultralytics lazily, so the API and detector-logic tests run
without the 105 MB of weights. CI runs both suites on every push.

## Security

Implemented:

- Session authentication on **every** API route, the incident media under
  `/processed/`, and the live stream proxy
- Role separation; admins only for user management, settings and camera
  configuration
- RTSP credentials redacted from `/api/cameras` for non-admin accounts
- No default credentials, and no hardcoded session key
- CORS restricted to configured origins
- Both services on loopback by default; upload size cap and extension allowlist
- Worker to clip-saver hand-off uses images plus a JSON manifest, not pickle

Your responsibility when deploying:

- TLS via a reverse proxy, with `VIGILENS_HTTPS=1`
- Strong RTSP passwords, and ideally a separate VLAN for cameras
- **A data retention policy and a job that enforces it.** Clips accumulate in
  `backend/processed_data/` indefinitely; nothing prunes them. This is a real
  gap, not an oversight in the documentation.
- Notice to the people being recorded

## Troubleshooting

**`RuntimeError: SECRET_KEY is not set`** — intended. Set `SECRET_KEY`, or
`VIGILENS_DEV=1` for local work.

**`FileNotFoundError: Model file not found`** — weights missing, see
[`docs/MODELS.md`](docs/MODELS.md).

**`FFmpeg processing failed`** — check that `ffmpeg -version` resolves.

**Live feed shows "Stream Offline"** — confirm `run_all.py` started the relay,
that `cameras.json` exists and is valid JSON, and that you are logged in; the
stream proxy returns 401 to an anonymous browser.

**Camera will not connect** — test the RTSP URL in VLC first.

**High CPU with several cameras** — raise `FRAME_STRIDE` (then recalibrate the
threshold), reduce resolution, or use a GPU.

## Repository layout

```
backend/
  app.py                 API entrypoint and CLI commands
  run_all.py             starts API, relay and workers
  worker.py              per-camera capture, tracking and scoring
  save_clip.py           incident clip encoding
  config.py              all configuration and detection parameters
  vigilens_core/
    api/                 auth, cameras, dashboard, settings, tasks, video
    database/models.py   User, Incident, Task, SystemSettings
    processing/          pose_estimator, anomaly_detector, model_architectures
  scripts/
    evaluate.py          labeled-set evaluation harness
    metrics.py           ROC / PR / threshold sweep
  tests/                 74 tests, no weights required
docs/
  EVALUATION.md          how to calibrate the threshold honestly
  MODELS.md              obtaining the weights
MODEL_CARD.md            what the model does, what is unmeasured, known limits
frontend/                React dashboard
```

## Contributing

Match the existing style, keep `ruff check .` and `pytest` green, and add tests
for behaviour changes. If you touch the detector, update
[`MODEL_CARD.md`](MODEL_CARD.md) in the same commit — especially the Performance
table.

## License

MIT — see [`LICENSE`](LICENSE).

## Acknowledgments

Adamson University Computer Science Program · Ultralytics (YOLOv11, ByteTrack) ·
OpenCV · PyTorch · React. The graph-convolution components follow ST-GCN
(Yan, Xiong & Lin, AAAI 2018); see
[`MODEL_CARD.md`](MODEL_CARD.md#provenance-and-attribution) for outstanding
attribution work.

---

**Project type:** Capstone · **Academic year:** 2024–2025
