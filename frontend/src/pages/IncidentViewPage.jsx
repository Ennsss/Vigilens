// frontend/src/pages/IncidentViewPage.jsx
import React, { useState, useEffect } from "react";
import { FiSearch, FiList, FiGrid, FiArrowDown, FiArrowUp } from "react-icons/fi"; // Added FiArrowUp

// Import the date picker and its default CSS
import DatePicker from "react-datepicker";
import "react-datepicker/dist/react-datepicker.css";

// Import your custom components and services
import { getIncidents } from "../services/api";
import Pagination from "../components/dashboard/Pagination.jsx";
import IncidentCard from "../components/dashboard/IncidentCard.jsx";
import IncidentListItem from "../components/dashboard/IncidentListItem.jsx";

// Import the custom CSS
import "./IncidentViewPage.css"; 

const IncidentViewPage = () => {
  // --- STATE MANAGEMENT ---
  const [viewMode, setViewMode] = useState('grid');
  const [allIncidents, setAllIncidents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [dateRange, setDateRange] = useState([null, null]);
  
  // --- 1. STATE FOR SORTING ---
  const [sortOrder, setSortOrder] = useState('desc'); // 'desc' for Latest, 'asc' for Oldest

  const [startDate, endDate] = dateRange;
  const incidentsPerPage = viewMode === 'grid' ? 9 : 10;

  // Fetch initial data
  useEffect(() => {
    const fetchIncidents = async () => {
      try {
        setLoading(true);
        const response = await getIncidents();
        setAllIncidents(response.data.length > 0 ? response.data : []);
      } catch (err) {
        setError("Failed to fetch incidents.");
        console.error(err);
      } finally {
        setLoading(false);
      }
    };
    fetchIncidents();
  }, []);
  
  // Reset pagination to page 1 whenever filters or view/sort mode change
  useEffect(() => {
    setCurrentPage(1);
  }, [viewMode, dateRange, sortOrder]);

  const toggleViewMode = () => {
    setViewMode(currentMode => (currentMode === 'grid' ? 'list' : 'grid'));
  };

  // --- 2. FUNCTION TO TOGGLE SORT ORDER ---
  const toggleSortOrder = () => {
    setSortOrder(currentOrder => (currentOrder === 'desc' ? 'asc' : 'desc'));
  };

  // --- 3. DATA PROCESSING PIPELINE ---

  // a. Apply date filter first
  const filteredIncidents = allIncidents.filter(incident => {
    if (!startDate || !endDate) return true;
    const incidentDate = new Date(incident.timestamp);
    return incidentDate >= startDate && incidentDate <= endDate;
  });

  // b. Then apply sorting
  const sortedIncidents = [...filteredIncidents].sort((a, b) => {
    const dateA = new Date(a.timestamp);
    const dateB = new Date(b.timestamp);
    return sortOrder === 'desc' ? dateB - dateA : dateA - dateB;
  });

  // c. Finally, apply pagination
  const totalPages = Math.ceil(sortedIncidents.length / incidentsPerPage);
  const indexOfLastIncident = currentPage * incidentsPerPage;
  const indexOfFirstIncident = indexOfLastIncident - incidentsPerPage;
  const currentIncidents = sortedIncidents.slice(indexOfFirstIncident, indexOfLastIncident);

  const handlePageChange = (pageNumber) => {
    setCurrentPage(pageNumber);
  };

  return (
    <div className="incident-review-page">
      <header className="page-header">
        <h1>Incident Review</h1>
        <div className="controls-container">
          <button onClick={toggleViewMode} className="control-btn">
            {viewMode === 'grid' ? <FiGrid /> : <FiList />}
            <span>View</span>
          </button>
          
          <div className="date-picker-wrapper">
            <DatePicker selectsRange={true} startDate={startDate} endDate={endDate} onChange={(update) => setDateRange(update)} isClearable={true} showTimeSelect dateFormat="yyyy-MM-dd h:mm aa" placeholderText="Filter by date & time" className="date-picker-input" />
          </div>

          {/* --- 4. DYNAMIC SORT BUTTON --- */}
          <button onClick={toggleSortOrder} className="control-btn">
            {sortOrder === 'desc' ? <FiArrowDown /> : <FiArrowUp />}
            <span>{sortOrder === 'desc' ? 'Latest' : 'Oldest'}</span>
          </button>

          <div className="search-wrapper">
            <FiSearch className="search-icon" />
            <input type="text" placeholder="Search..." className="search-input" />
          </div>
        </div>
      </header>

      <div className={viewMode === 'grid' ? 'incidents-grid-container' : 'incidents-list-container'}>
        {loading && <p>Loading incidents...</p>}
        {error && <p style={{ color: "red" }}>{error}</p>}
        
        {!loading && !error && currentIncidents.map((incident) => 
          viewMode === 'grid' ? (
            <IncidentCard key={incident.id} id={incident.id} timestamp={new Date(incident.timestamp).toLocaleString()} cameraName={incident.camera_id} imageUrl={incident.thumbnail_url}/>
          ) : (
            <IncidentListItem key={incident.id} id={incident.id} timestamp={incident.timestamp} cameraName={incident.camera_id}/>
          )
        )}
        
        {!loading && sortedIncidents.length === 0 && <p>No incidents match the current filters.</p>}
      </div>

      {!loading && totalPages > 1 && (
        <Pagination currentPage={currentPage} totalPages={totalPages} onPageChange={handlePageChange} />
      )}
    </div>
  );
};

export default IncidentViewPage;