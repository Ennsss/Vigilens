// frontend/src/pages/CamerasPage.jsx
import React, { useEffect, useRef, useState } from "react";
import { getCameras, updateCameras } from "../services/api";
import "./CamerasPage.css";
import { FiTrash2, FiPlus, FiSettings, FiX } from "react-icons/fi";

// Relative, so it goes through the authenticated backend proxy and carries the
// session cookie. Pointing an <img> straight at the relay on :8080 bypassed
// login entirely, and the relay is now bound to loopback anyway.
const STREAM_BASE_URL = "/api/stream";

const CamerasPage = () => {
  const [cameras, setCameras] = useState([]);
  const [newCamId, setNewCamId] = useState("");
  const [newCamUrl, setNewCamUrl] = useState("");
  const [error, setError] = useState("");
  const [showManagement, setShowManagement] = useState(false);

  const fetchCameras = async () => {
    try {
      const response = await getCameras();
      setCameras(response.data);
    } catch (err) {
      setError("Failed to load camera list.");
    }
  };

  useEffect(() => {
    fetchCameras();
  }, []);

  const handleAddCamera = async (e) => {
    e.preventDefault();
    if (!newCamId || !newCamUrl) {
      setError("Both Camera ID and RTSP URL are required.");
      return;
    }
    const newCamera = { id: newCamId, rtsp_url: newCamUrl };
    const updatedCameras = [...cameras, newCamera];
    try {
      await updateCameras(updatedCameras);
      setCameras(updatedCameras);
      setNewCamId("");
      setNewCamUrl("");
      setError("");
    } catch (err) {
      setError("Failed to save new camera.");
    }
  };

  const handleRemoveCamera = async (idToRemove) => {
    const updatedCameras = cameras.filter((cam) => cam.id !== idToRemove);
    try {
      await updateCameras(updatedCameras);
      setCameras(updatedCameras);
    } catch (err) {
      setError("Failed to remove camera.");
    }
  };

  return (
    <div className="cameras-page">
      {/* Enhanced Floating Action Button */}
      <div className="fab-container">
        <button
          className="fab"
          onClick={() => setShowManagement(true)}
          title="Manage Cameras"
        >
          <FiSettings className="fab-icon" />
          <span className="fab-text">Manage</span>
        </button>
      </div>

      {/* Management Modal */}
      {showManagement && (
        <div className="modal-overlay" onClick={() => setShowManagement(false)}>
          <div
            className="management-modal"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="modal-header">
              <h1 className="modal-title">Camera Management</h1>
              <button
                className="close-button"
                onClick={() => setShowManagement(false)}
              >
                <FiX />
              </button>
            </div>

            <div className="modal-content">
              <p className="restart-notice">
                Note: After adding or removing cameras, you must restart the
                backend for changes to take effect.
              </p>
              <form onSubmit={handleAddCamera} className="camera-form">
                <input
                  type="text"
                  placeholder="New Camera ID (e.g., CCTV-2)"
                  value={newCamId}
                  onChange={(e) => setNewCamId(e.target.value)}
                  className="camera-input"
                />
                <input
                  type="text"
                  placeholder="RTSP URL (or '0' for webcam)"
                  value={newCamUrl}
                  onChange={(e) => setNewCamUrl(e.target.value)}
                  className="camera-input"
                />
                <button type="submit" className="add-button">
                  <FiPlus /> Add Camera
                </button>
              </form>
              {error && <p className="error-message">{error}</p>}
              <div className="camera-list">
                {cameras.map((cam) => (
                  <div key={cam.id} className="camera-list-item">
                    <div className="camera-info">
                      <strong>ID:</strong> {cam.id} <br />
                      <strong>URL:</strong> {cam.rtsp_url}
                    </div>
                    <button
                      onClick={() => handleRemoveCamera(cam.id)}
                      className="remove-button"
                    >
                      <FiTrash2 />
                    </button>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Live Feeds Section */}
      <div className="feed-section">
        <h2>Live Feeds</h2>
        <div className="feed-grid">
          {cameras.map((cam) => (
            <div key={cam.id} className="feed-container">
              <h3>{cam.id}</h3>
              <div className="feed-placeholder">
                <img
                  src={`${STREAM_BASE_URL}/${cam.id}`}
                  alt={`Live feed from ${cam.id}`}
                  className="live-video-feed"
                  // Show a placeholder if the image fails to load
                  onError={(e) => {
                    e.target.style.display = "none";
                    e.target.nextSibling.style.display = "flex";
                  }}
                  onLoad={(e) => {
                    e.target.style.display = "block";
                    e.target.nextSibling.style.display = "none";
                  }}
                />
                <div className="stream-status">
                  Stream Offline or Loading...
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

export default CamerasPage;
