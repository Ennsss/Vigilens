// frontend/src/pages/IncidentViewPage.jsx
import React, { useState, useEffect } from "react";
import {
  FiSearch,
  FiList,
  FiGrid,
  FiArrowDown,
  FiArrowUp,
} from "react-icons/fi";
import DatePicker from "react-datepicker";
import "react-datepicker/dist/react-datepicker.css";
import { getIncidents } from "../services/api";
import Pagination from "../components/dashboard/Pagination.jsx";
import IncidentCard from "../components/dashboard/IncidentCard.jsx";
import IncidentListItem from "../components/dashboard/IncidentListItem.jsx";
import "./IncidentViewPage.css";

const IncidentViewPage = () => {
  const [viewMode, setViewMode] = useState("grid");
  const [allIncidents, setAllIncidents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [dateRange, setDateRange] = useState([null, null]);
  const [sortOrder, setSortOrder] = useState("desc");
  const [searchTerm, setSearchTerm] = useState(""); // State for search input

  const [startDate, endDate] = dateRange;
  const incidentsPerPage = viewMode === "grid" ? 9 : 10;

  useEffect(() => {
    const fetchIncidents = async () => {
      try {
        setLoading(true);
        const response = await getIncidents();
        setAllIncidents(response.data || []);
      } catch (err) {
        setError("Failed to fetch incidents.");
        console.error(err);
      } finally {
        setLoading(false);
      }
    };
    fetchIncidents();
  }, []);

  // Reset pagination when filters change
  useEffect(() => {
    setCurrentPage(1);
  }, [viewMode, dateRange, sortOrder, searchTerm]);

  const toggleViewMode = () =>
    setViewMode((m) => (m === "grid" ? "list" : "grid"));
  const toggleSortOrder = () =>
    setSortOrder((o) => (o === "desc" ? "asc" : "desc"));

  // Chain of processing: filter by date -> filter by search -> sort
  const processedIncidents = allIncidents
    .filter((incident) => {
      if (!startDate || !endDate) return true;
      const incidentDate = new Date(incident.timestamp);
      // Set end date to the end of the day for inclusive filtering
      const endOfDay = new Date(endDate);
      endOfDay.setHours(23, 59, 59, 999);
      return incidentDate >= startDate && incidentDate <= endOfDay;
    })
    .filter((incident) => {
      const searchLower = searchTerm.toLowerCase();
      if (!searchLower) return true;
      return (
        incident.id.toString().includes(searchLower) ||
        incident.camera_id.toLowerCase().includes(searchLower)
      );
    })
    .sort((a, b) => {
      const dateA = new Date(a.timestamp);
      const dateB = new Date(b.timestamp);
      return sortOrder === "desc" ? dateB - dateA : dateA - dateB;
    });

  const totalPages = Math.ceil(processedIncidents.length / incidentsPerPage);
  const currentIncidents = processedIncidents.slice(
    (currentPage - 1) * incidentsPerPage,
    currentPage * incidentsPerPage
  );

  return (
    <div className="incident-review-page">
      <header className="page-header">
        <h1>Incident Review</h1>
        <div className="controls-container">
          <button onClick={toggleViewMode} className="control-btn">
            {viewMode === "grid" ? <FiList /> : <FiGrid />}
            <span>View</span>
          </button>

          <div className="date-picker-wrapper">
            <DatePicker
              selectsRange={true}
              startDate={startDate}
              endDate={endDate}
              onChange={(update) => setDateRange(update)}
              isClearable={true}
              showTimeSelect
              dateFormat="yyyy-MM-dd h:mm aa"
              placeholderText="Filter by date & time"
              className="date-picker-input"
            />
          </div>

          <button onClick={toggleSortOrder} className="control-btn">
            {sortOrder === "desc" ? <FiArrowDown /> : <FiArrowUp />}
            <span>{sortOrder === "desc" ? "Latest" : "Oldest"}</span>
          </button>

          <div className="search-wrapper">
            <FiSearch className="search-icon" />
            <input
              type="text"
              placeholder="Search ID or Camera..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="search-input"
            />
          </div>
        </div>
      </header>

      <div
        className={
          viewMode === "grid"
            ? "incidents-grid-container"
            : "incidents-list-container"
        }
      >
        {loading && <p>Loading incidents...</p>}
        {error && <p style={{ color: "red" }}>{error}</p>}

        {!loading &&
          !error &&
          currentIncidents.map((incident) =>
            viewMode === "grid" ? (
              <IncidentCard
                key={incident.id}
                id={incident.id}
                timestamp={new Date(incident.timestamp).toLocaleString()}
                cameraName={incident.camera_id}
                imageUrl={incident.thumbnail_url}
              />
            ) : (
              <IncidentListItem
                key={incident.id}
                id={incident.id}
                timestamp={incident.timestamp}
                cameraName={incident.camera_id}
              />
            )
          )}

        {!loading && processedIncidents.length === 0 && (
          <p>No incidents match the current filters.</p>
        )}
      </div>

      {!loading && totalPages > 1 && (
        <Pagination
          currentPage={currentPage}
          totalPages={totalPages}
          onPageChange={setCurrentPage}
        />
      )}
    </div>
  );
};

export default IncidentViewPage;
