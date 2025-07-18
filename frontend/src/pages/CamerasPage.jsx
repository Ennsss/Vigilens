// frontend/src/pages/CamerasPage.jsx
import React from "react";
import "./CamerasPage.css";

// The URL of our new streaming server
// IMPORTANT: Vite proxy does NOT work for MJPEG streams. We must use the full URL.
const STREAM_URL = "http://127.0.0.1:8080/stream/LAPTOP-WEBCAM";

const CamerasPage = () => {
  return (
    <div className="cameras-page">
      <h1 className="cameras-title">Live Camera Feed (Annotated)</h1>
      <div className="camera-container">
        {/* An <img> tag is the standard way to display an MJPEG stream */}
        <img
          src={STREAM_URL}
          alt="Live feed from webcam"
          className="live-video-feed"
        />
      </div>
    </div>
  );
};

export default CamerasPage;
