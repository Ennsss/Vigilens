// frontend/src/components/layout/Navbar.jsx
import React, { useState, useEffect } from "react";
import { NavLink } from "react-router-dom";
import "./Navbar.css";
import {
  FiCamera,
  FiHome,
  FiUpload,
  FiVideo,
  FiList,
  FiMenu,
  FiX,
} from "react-icons/fi";

const Navbar = () => {
  const [isCollapsed, setIsCollapsed] = useState(false);

  // Check if we're on mobile and set initial state accordingly
  useEffect(() => {
    const checkMobile = () => {
      setIsCollapsed(window.innerWidth <= 768);
    };

    checkMobile();
    window.addEventListener("resize", checkMobile);

    return () => window.removeEventListener("resize", checkMobile);
  }, []);

  const toggleNavbar = () => {
    setIsCollapsed(!isCollapsed);
  };

  return (
    <>
      {/* Mobile overlay when navbar is expanded */}
      {!isCollapsed && (
        <div className="navbar-overlay" onClick={() => setIsCollapsed(true)} />
      )}

      <nav className={`navbar ${isCollapsed ? "collapsed" : ""}`}>
        <div className="navbar-header">
          <div className="navbar-logo">
            <FiCamera />
          </div>
          {!isCollapsed && <h1 className="navbar-title">VigiLens</h1>}
          <button className="navbar-toggle" onClick={toggleNavbar}>
            {isCollapsed ? <FiMenu /> : <FiX />}
          </button>
        </div>
        <ul className="nav-list">
          <li>
            <NavLink to="/" className="nav-link" end title="Dashboard">
              <FiHome className="nav-icon" />
              {!isCollapsed && <span className="nav-text">Dashboard</span>}
            </NavLink>
          </li>
          <li>
            <NavLink to="/incidents" className="nav-link" title="Incident View">
              <FiList className="nav-icon" />
              {!isCollapsed && <span className="nav-text">Incident View</span>}
            </NavLink>
          </li>
          <li>
            <NavLink to="/cameras" className="nav-link" title="Live Cameras">
              <FiVideo className="nav-icon" />
              {!isCollapsed && <span className="nav-text">Live Cameras</span>}
            </NavLink>
          </li>
          <li>
            <NavLink to="/upload" className="nav-link" title="Upload Video">
              <FiUpload className="nav-icon" />
              {!isCollapsed && <span className="nav-text">Upload Video</span>}
            </NavLink>
          </li>
        </ul>
      </nav>
    </>
  );
};

export default Navbar;
