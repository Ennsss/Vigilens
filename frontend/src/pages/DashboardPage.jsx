// frontend/src/pages/DashboardPage.jsx
import React, { useState, useEffect } from "react";
import { Link, useNavigate } from "react-router-dom";
import { FiPlus } from "react-icons/fi";
import { getIncidents } from "../services/api";
import IncidentCard from "../components/dashboard/IncidentCard.jsx";
import "./DashboardPage.css";

const DashboardPage = () => {
  const [incidents, setIncidents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const navigate = useNavigate();

  useEffect(() => {
    // This function fetches the latest incidents from the backend
    const fetchIncidents = async () => {
      try {
        // We don't need to set loading to true on every poll, only the first time
        // setLoading(true);
        const response = await getIncidents();
        setIncidents(response.data);
      } catch (err) {
        // Only set the error if it's the first fetch that fails
        if (loading) {
          setError("Failed to fetch incidents. Is the backend server running?");
        }
        console.error(err);
      } finally {
        // Only set loading to false on the very first fetch
        if (loading) {
          setLoading(false);
        }
      }
    };

    // Fetch incidents immediately when the component mounts
    fetchIncidents();

    // --- THIS IS THE KEY CHANGE ---
    // Set up a polling interval to automatically refresh the incident list
    // every 5 seconds (5000 milliseconds) for a real-time experience.
    const interval = setInterval(fetchIncidents, 5000);

    // This is a cleanup function. It runs when the component is unmounted
    // to prevent memory leaks by stopping the interval.
    return () => clearInterval(interval);
  }, [loading]); // The dependency array ensures the initial loading state is handled correctly.

  const handleCardClick = (incidentId) => {
    navigate(`/incident/${incidentId}`);
  };

  return (
    <div className="dashboard-page">
      <header className="dashboard-header">
        <h1 className="dashboard-title">Incident Dashboard</h1>
        <Link to="/upload" className="upload-button">
          <FiPlus />
          Upload Video
        </Link>
      </header>

      <div className="incidents-list">
        {loading && <p>Loading incidents...</p>}
        {error && <p style={{ color: "red" }}>{error}</p>}
        {!loading && !error && incidents.length === 0 && (
          <p>
            No incidents found. Upload a video or monitor a live feed to begin.
          </p>
        )}
        {incidents.map((incident) => (
          <IncidentCard
            key={incident.id}
            id={incident.id}
            timestamp={new Date(incident.timestamp).toLocaleString()}
            cameraName={incident.camera_id}
            imageUrl={incident.thumbnail_url}
            onClick={() => handleCardClick(incident.id)}
          />
        ))}
      </div>
    </div>
  );
};

export default DashboardPage;
