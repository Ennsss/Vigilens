// frontend/src/pages/DashboardPage.jsx
import React, { useState, useEffect } from "react";
import { Link, useNavigate } from "react-router-dom";
import { getIncidents, getDashboardStats } from "../services/api";
import { useAuth } from "../hooks/useAuth";
import IncidentCard from "../components/dashboard/IncidentCard.jsx";
import StorageActionButton from "../components/settings/StorageActionButton.jsx";
import "./DashboardPage.css";

const DashboardPage = () => {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [stats, setStats] = useState({
    total_incidents: 0,
    active_cameras: 0,
    top_cameras: [],
  });
  const [recentIncidents, setRecentIncidents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showQuickSetup, setShowQuickSetup] = useState(false);

  useEffect(() => {
    const fetchDashboardData = async () => {
      try {
        setLoading(true);
        // Fetch both stats and recent incidents in parallel
        const [statsResponse, incidentsResponse] = await Promise.all([
          getDashboardStats(),
          getIncidents(),
        ]);
        setStats(statsResponse.data);
        setRecentIncidents(incidentsResponse.data.slice(0, 3));
      } catch (err) {
        console.error("Failed to load dashboard data:", err);
      } finally {
        setLoading(false);
      }
    };
    fetchDashboardData();
  }, []);

  const handleOpenSettings = () => {
    navigate("/settings");
  };

  if (loading) {
    return (
      <div className="dashboard-page">
        <p>Loading Dashboard...</p>
      </div>
    );
  }

  return (
    <div className="dashboard-page">
      <header className="dashboard-header">
        <h1 className="dashboard-title">Dashboard Overview</h1>
      </header>

      <div className="stats-grid">
        <div className="stat-card">
          <h2 className="stat-card-title">Total Incidents</h2>
          <p className="stat-card-value">{stats.total_incidents}</p>
        </div>
        <div className="stat-card">
          <h2 className="stat-card-title">Monitored Cameras</h2>
          <p className="stat-card-value">{stats.active_cameras}</p>
        </div>
        <div className="stat-card">
          <h2 className="stat-card-title">Top Cameras by Activity</h2>
          {stats.top_cameras.length > 0 ? (
            <ul className="top-cameras-list">
              {stats.top_cameras.map((cam) => (
                <li key={cam.id} className="top-cameras-item">
                  <span>{cam.id}</span>
                  <span className="count">{cam.count}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p>No incidents recorded.</p>
          )}
        </div>
      </div>

      <div className="recent-incidents-header">
        <h2>Most Recent Incidents</h2>
        <Link to="/incidents" className="view-all-button">
          View All Incidents
        </Link>
      </div>

      <div className="incidents-list">
        {recentIncidents.map((incident) => (
          <IncidentCard
            key={incident.id}
            id={incident.id}
            timestamp={new Date(incident.timestamp).toLocaleString()}
            cameraName={incident.camera_id}
            imageUrl={incident.thumbnail_url}
          />
        ))}
      </div>

      {/* Storage Action Button for easy access - admin only */}
      {user?.role === "admin" && (
        <StorageActionButton
          onOpenSettings={handleOpenSettings}
          userRole={user?.role}
        />
      )}
    </div>
  );
};

export default DashboardPage;
