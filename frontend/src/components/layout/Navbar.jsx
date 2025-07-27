// frontend/src/components/layout/Navbar.jsx
import React, { useState, useEffect } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import {
  FiCamera,
  FiHome,
  FiUpload,
  FiVideo,
  FiList,
  FiMenu,
  FiX,
  FiLogOut,
  FiUser,
  FiUsers,
  FiSettings,
} from "react-icons/fi";
import { useAuth } from "../../hooks/useAuth.jsx";
import "./Navbar.css";

const Navbar = () => {
  const [isCollapsed, setIsCollapsed] = useState(false);
  const auth = useAuth();
  const navigate = useNavigate();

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

  const handleLogout = async () => {
    await auth.logout();
    navigate("/login");
  };

  if (!auth.user) {
    return null; // Don't render navbar on login page
  }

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
          {auth.user.role === "admin" && (
            <>
              <li>
                <NavLink
                  to="/cameras"
                  className="nav-link"
                  title="Live Cameras"
                >
                  <FiVideo className="nav-icon" />
                  {!isCollapsed && (
                    <span className="nav-text">Live Cameras</span>
                  )}
                </NavLink>
              </li>
              <li>
                <NavLink to="/upload" className="nav-link" title="Upload Video">
                  <FiUpload className="nav-icon" />
                  {!isCollapsed && (
                    <span className="nav-text">Upload Video</span>
                  )}
                </NavLink>
              </li>
              <li>
                <NavLink
                  to="/users"
                  className="nav-link"
                  title="User Management"
                >
                  <FiUsers className="nav-icon" />
                  {!isCollapsed && (
                    <span className="nav-text">User Management</span>
                  )}
                </NavLink>
              </li>
            </>
          )}
        </ul>
        <div className="navbar-footer">
          <div className="user-info">
            <FiUser className="nav-icon" />
            {!isCollapsed && (
              <div className="user-details">
                <span className="user-name">{auth.user.username}</span>
                <span className="user-role">{auth.user.role}</span>
              </div>
            )}
          </div>
          <button
            onClick={handleLogout}
            className="nav-link logout-button"
            title="Logout"
          >
            <FiLogOut className="nav-icon" />
            {!isCollapsed && <span className="nav-text">Logout</span>}
          </button>
        </div>
      </nav>
    </>
  );
};

export default Navbar;
