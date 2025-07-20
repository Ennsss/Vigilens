// frontend/src/components/dashboard/IncidentListItem.jsx
import React from "react";
import { Link } from "react-router-dom";
import { FiVideo } from "react-icons/fi";
import "./IncidentListItem.css";

const IncidentListItem = ({ id, timestamp, cameraName }) => {
  const incidentDescription = `Incident #${id} - Camera: ${cameraName} - ${new Date(
    timestamp
  ).toLocaleString()}`;

  return (
    <Link to={`/incident/${id}`} className="incident-list-item">
      <FiVideo className="item-icon" />
      <span className="item-title">{incidentDescription}</span>
    </Link>
  );
};

export default IncidentListItem;
