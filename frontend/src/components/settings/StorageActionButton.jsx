// frontend/src/components/settings/StorageActionButton.jsx
import React, { useState } from "react";
import {
  BsHddStack,
  BsGear,
  BsQuestionCircle,
  BsX,
} from "react-icons/bs";
import "./StorageActionButton.css";

const StorageActionButton = ({ onOpenSettings, userRole }) => {
  const [isOpen, setIsOpen] = useState(false);

  const toggleMenu = () => {
    setIsOpen(!isOpen);
  };

  const handleAction = (action) => {
    action();
    setIsOpen(false);
  };

  return (
    <div className={`storage-action-button ${isOpen ? "open" : ""}`}>
      {/* Action Menu */}
      {isOpen && (
        <div className="action-menu">
          <button
            className="action-item"
            onClick={() => handleAction(onOpenSettings)}
            title="Open detailed settings"
          >
            <BsGear className="action-icon" />
            <span className="action-text">
              {userRole === "admin" ? "Storage Settings" : "View Settings"}
            </span>
          </button>

          <div className="action-item info">
            <BsQuestionCircle className="action-icon" />
            <div className="action-text">
              <strong>Storage Help</strong>
              <small>Manage where video data is saved</small>
            </div>
          </div>
        </div>
      )}

      {/* Main FAB */}
      <button
        className="storage-fab"
        onClick={toggleMenu}
        title="Storage Management"
      >
        {isOpen ? <BsX /> : <BsHddStack />}
      </button>
    </div>
  );
};

export default StorageActionButton;
