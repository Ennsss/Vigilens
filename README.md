# VigiLens / Camonyou: An Intelligent Surveillance System

VigiLens is a comprehensive, AI-powered surveillance system designed to detect suspicious shoplifting behaviors for both real-time monitoring and post-event security investigations. The system leverages state-of-the-art pose estimation to analyze video feeds, flag anomalies, and present findings in a centralized, user-friendly web interface.

This project was developed as a Capstone for the Bachelor of Science in Computer Science program at Adamson University.

## Features

- **Post-Event Analysis:** Upload recorded surveillance footage for automated analysis. The system processes videos in the background and logs any detected incidents.
- **Live Camera Monitoring:** Connect to and process multiple live camera feeds (including webcams and standard RTSP streams) in real-time.
- **AI-Powered Anomaly Detection:** Utilizes a **YOLOv11** model for real-time human pose estimation, which serves as the input for a placeholder anomaly detection model to flag suspicious actions.
- **Interactive Web Dashboard:** A centralized React-based user interface for all system interactions.
  - **Dashboard Overview:** Displays at-a-glance statistics like total incidents and active cameras.
  - **Incident View:** A detailed log of all flagged events, which can be reviewed with video evidence.
  - **Live Camera View:** Shows live, annotated feeds from all connected cameras.
  - **Camera Management:** Dynamically add or remove camera feeds through the UI without code changes.
- **Scalable Multi-Process Architecture:** The backend is architected with independent, communicating services (web server, stream server, AI workers) to ensure the UI remains responsive while handling intensive, continuous video processing.

## How It Works

The VigiLens system is composed of three main backend services and a React frontend, managed by a single master script.

1.  **Main Web Server (`app.py`):** A Flask application run with Waitress. It serves the compiled React frontend, provides the main data API (for incidents, stats, etc.), and serves processed video clips.
2.  **Live Stream Server (`stream_server.py`):** A lightweight Flask application that serves live, annotated video frames as a Motion JPEG (MJPEG) stream, which can be viewed directly in a web browser.
3.  **AI Worker Processes (`worker.py`):** For each camera defined in `cameras.json`, a dedicated worker process is launched. This worker continuously:
    - Connects to the video feed (webcam or RTSP).
    - Performs pose estimation on each frame using the YOLOv11 model.
    - Sends the annotated frame to the Live Stream Server.
    - Feeds pose data to an anomaly detection model.
    - If an anomaly is detected, it spawns a separate `save_clip.py` process to save video evidence and log the incident to the database without interrupting the live feed.

---

## Technical Stack

- **Backend:** Python, Flask, Waitress, SQLAlchemy, OpenCV, Ultralytics (YOLOv11), FFmpeg
- **Frontend:** JavaScript, React, Vite, Axios, `react-icons`
- **Database:** SQLite

---

## Setup and Installation Guide

Follow these steps to set up and run the VigiLens project on your local machine.

### Prerequisites

- **Python** (3.10 or higher recommended)
- **Node.js** and **npm**
- **FFmpeg:** You must install FFmpeg and ensure its `bin` directory is added to your system's PATH environment variable.
  - _Verify:_ Open a new terminal and run `ffmpeg -version`. You should see version information.

### 1. Clone the Repository

```bash
git clone https://github.com/bear-hunter/Camonyou.git
cd Camonyou
```

### 2. Backend Setup

All backend commands should be run from the `backend` directory.

```bash
# Navigate to the backend folder
cd backend

# Create and activate a Python virtual environment
python -m venv venv
.\venv\Scripts\activate  # On Windows
# source venv/bin/activate  # On macOS/Linux

# Install all required Python packages
pip install -r requirements.txt

# Place your trained model file in the 'models' directory
# Ensure the file is named: backend/models/yolov11s-pose.pt
```

### 3. Frontend Setup

All frontend commands should be run from the `frontend` directory in a **separate terminal**.

```bash
# Navigate to the frontend folder
cd frontend

# Install all required Node.js packages
npm install
npm install axios react-router-dom @mui/material @emotion/react @emotion/styled react-player
```

### 4. Configure Cameras

Before running the system, you must configure the cameras you want to monitor.

1.  Open the `backend/cameras.json` file.
2.  Modify the entries as needed:
    - To use your laptop's built-in webcam, set the `rtsp_url` to `"0"`.
    - To use a real CCTV camera, provide its full RTSP URL.

**Example `cameras.json`:**

```json
[
  {
    "id": "LAPTOP-WEBCAM",
    "rtsp_url": "0"
  },
  {
    "id": "CCTV-1-LOBBY",
    "rtsp_url": "rtsp://user:pass@192.168.1.50/stream1"
  }
]
```

### 5. Running the Application

You will need **two terminals** running simultaneously.

**Terminal 1: Start the Entire Backend**

- Navigate to the `backend` directory.
- Ensure your virtual environment is active.
- Run the master script:

```bash
python run_all.py
```

This single command will start the main web server, the live stream server, and the AI workers for all configured cameras.

**Terminal 2: Start the Frontend**

- Navigate to the `frontend` directory.
- Run the Vite development server:

```bash
npm run dev
```

### 6. Access VigiLens

Once both servers are running, open your web browser and navigate to:

**`http://localhost:5173`**

You can now use all the features of the VigiLens application.

```

```
