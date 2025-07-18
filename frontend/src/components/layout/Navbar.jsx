// frontend/src/components/layout/Navbar.jsx
import React from "react";
import { NavLink } from "react-router-dom";
import "./Navbar.css";

// Import the necessary icons, including FiVideo
import { FiCamera, FiHome, FiUpload, FiVideo } from "react-icons/fi";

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
          {/* Link to the Dashboard */}
          <NavLink to="/" className="nav-link" end>
            <FiHome className="nav-icon" />
            <span className="nav-text">Dashboard</span>
          </NavLink>
        </li>

        {/* --- THIS IS THE CORRECTED PART --- */}
        {/* Link to the new Live Cameras page */}
        <li>
          <NavLink to="/cameras" className="nav-link">
            <FiVideo className="nav-icon" />
            <span className="nav-text">Live Cameras</span>
          </NavLink>
        </li>

        {/* Link to the Upload page */}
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
