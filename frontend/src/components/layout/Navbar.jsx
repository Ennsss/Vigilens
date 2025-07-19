// frontend/src/components/layout/Navbar.jsx
import React from "react";
import { NavLink } from "react-router-dom";
import "./Navbar.css";
import { FiCamera, FiHome, FiUpload, FiVideo, FiList } from "react-icons/fi"; // Added FiList

const Navbar = () => {
  return (
    <nav className="navbar">
      <div className="navbar-header">
        <div className="navbar-logo">
          <FiCamera />
        </div>
        <h1 className="navbar-title">VigiLens</h1>
      </div>
      <ul className="nav-list">
        <li>
          <NavLink to="/" className="nav-link" end>
            <FiHome className="nav-icon" />
            <span className="nav-text">Dashboard</span>
          </NavLink>
        </li>
        {/* --- NEW LINK FOR INCIDENT VIEW --- */}
        <li>
          <NavLink to="/incidents" className="nav-link">
            <FiList className="nav-icon" />
            <span className="nav-text">Incident View</span>
          </NavLink>
        </li>
        <li>
          <NavLink to="/cameras" className="nav-link">
            <FiVideo className="nav-icon" />
            <span className="nav-text">Live Cameras</span>
          </NavLink>
        </li>
        <li>
          <NavLink to="/upload" className="nav-link">
            <FiUpload className="nav-icon" />
            <span className="nav-text">Upload Video</span>
          </NavLink>
        </li>
      </ul>
    </nav>
  );
};

export default Navbar;
