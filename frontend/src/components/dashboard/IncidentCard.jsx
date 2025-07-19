// frontend/src/components/dashboard/IncidentCard.jsx
import React from "react";
import { Link } from "react-router-dom";
import "./IncidentCard.css";
import { BsClock, BsCameraVideo } from "react-icons/bs";

const IncidentCard = ({ id, timestamp, cameraName, imageUrl }) => {
  return (
    <Link to={`/incident/${id}`} className="incident-card-link">
      <div className="incident-image-placeholder">
        {/* This check prevents a crash if imageUrl is missing */}
        {imageUrl ? (
          <img
            src={imageUrl}
            alt={`Incident ${id}`}
            className="incident-image"
          />
        ) : (
          <span>Preview Unavailable</span>
        )}
      </div>
      <div className="incident-content">
        <h3>Incident #{id}</h3>
        <div className="info-item">
          <BsClock className="info-icon" />
          <span>{timestamp || "N/A"}</span>
        </div>
        <div className="info-item">
          <BsCameraVideo className="info-icon" />
          <span>Camera: {cameraName || "N/A"}</span>
        </div>
        <div className="review-button">REVIEW INCIDENT</div>
      </div>
    </Link>
  );
};

export default IncidentCard;
