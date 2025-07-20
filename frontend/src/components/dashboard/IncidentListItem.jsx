// frontend/src/components/dashboard/IncidentListItem.jsx
import React from 'react';
import { Link } from 'react-router-dom';
import { FiVideo } from 'react-icons/fi'; // Using a video icon
import './IncidentListItem.css'; // We will create this CSS file next

const IncidentListItem = ({ id, timestamp, cameraName }) => {
  // Combine the details into a single descriptive string
  const incidentDescription = `Incident #${id} - Camera: ${cameraName} - ${new Date(timestamp).toLocaleString()}`;

  return (
    <Link to={`/incident/${id}`} className="incident-list-item">
      <FiVideo className="item-icon" />
      <span className="item-title">{incidentDescription}</span>
    </Link>
  );
};

export default IncidentListItem;