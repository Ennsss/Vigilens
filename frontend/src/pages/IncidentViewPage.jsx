// frontend/src/pages/IncidentViewPage.jsx
import React, { useState, useEffect, useMemo } from "react";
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
  const [searchTerm, setSearchTerm] = useState("");

  const [startDate, endDate] = dateRange;
  const incidentsPerPage = viewMode === "grid" ? 9 : 10;

  useEffect(() => {
    const fetchIncidents = async () => {
      try {
        setLoading(true);
        const response = await getIncidents();
        setAllIncidents(response.data || []);
      } catch (err) {
        setError("Failed to fetch incidents. Is the backend server running?");
        console.error(err);
      } finally {
        setLoading(false);
      }
    };
    fetchIncidents();
  }, []);

  const processedIncidents = useMemo(() => {
    return allIncidents
      .filter((incident) => {
        if (!startDate || !endDate) return true;
        const incidentDate = new Date(incident.timestamp);
        return incidentDate >= startDate && incidentDate <= endDate;
      })
      .filter((incident) => {
        const searchLower = searchTerm.toLowerCase();
        if (!searchLower) return true;
        return (
          incident.id.toString().includes(searchLower) ||
          incident.camera_id.toLowerCase().includes(searchLower) ||
          new Date(incident.timestamp)
            .toLocaleString()
            .toLowerCase()
            .includes(searchLower)
        );
      })
      .sort((a, b) => {
        const dateA = new Date(a.timestamp);
        const dateB = new Date(b.timestamp);
        return sortOrder === "desc" ? dateB - dateA : dateA - dateB;
      });
    // startDate/endDate are destructured from dateRange, so depending on
    // dateRange already covers them. The exhaustive-deps rule cannot see
    // through the destructuring and warns anyway.
  }, [allIncidents, dateRange, searchTerm, sortOrder]);

  useEffect(() => {
    setCurrentPage(1);
  }, [viewMode, processedIncidents]);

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
          <button
            onClick={() => setViewMode((m) => (m === "grid" ? "list" : "grid"))}
            className="control-btn"
          >
            {viewMode === "grid" ? <FiList /> : <FiGrid />}
            <span>View</span>
          </button>

          <div className="date-picker-wrapper">
            <div className="date-range-container">
              <DatePicker
                selected={startDate}
                onChange={(date) => setDateRange([date, endDate])}
                showTimeSelect={true}
                timeIntervals={15}
                timeCaption="Time"
                dateFormat="MM/dd/yyyy h:mm aa"
                placeholderText="Start date & time"
                className="date-picker-input start-date"
                maxDate={endDate || new Date()}
                minDate={new Date("2020-01-01")}
                isClearable={true}
              />
              <span className="date-range-separator">to</span>
              <DatePicker
                selected={endDate}
                onChange={(date) => setDateRange([startDate, date])}
                showTimeSelect={true}
                timeIntervals={15}
                timeCaption="Time"
                dateFormat="MM/dd/yyyy h:mm aa"
                placeholderText="End date & time"
                className="date-picker-input end-date"
                minDate={startDate || new Date("2020-01-01")}
                maxDate={new Date()}
                isClearable={true}
              />
            </div>
          </div>

          <button
            onClick={() => setSortOrder((o) => (o === "desc" ? "asc" : "desc"))}
            className="control-btn"
          >
            {sortOrder === "desc" ? <FiArrowDown /> : <FiArrowUp />}
            <span>{sortOrder === "desc" ? "Latest" : "Oldest"}</span>
          </button>

          <div className="search-wrapper">
            <FiSearch className="search-icon" />
            <input
              type="text"
              placeholder="Search ID, Camera, Date..."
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
