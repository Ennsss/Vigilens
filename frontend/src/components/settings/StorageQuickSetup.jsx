// frontend/src/components/settings/StorageQuickSetup.jsx
import React, { useState } from "react";
import {
  BsFolderPlus,
  BsCheckCircle,
  BsExclamationTriangle,
  BsInfoCircle,
  BsHdd,
  BsLightbulb,
} from "react-icons/bs";
import { quickStorageSetup } from "../../services/api";
import "./StorageQuickSetup.css";

const StorageQuickSetup = ({ onSetupComplete }) => {
  const [basePath, setBasePath] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");

  const handleQuickSetup = async (e) => {
    e.preventDefault();
    if (!basePath.trim()) {
      setError("Please enter a base directory path");
      return;
    }

    setLoading(true);
    setError("");
    setResult(null);

    try {
      const response = await quickStorageSetup(basePath.trim());
      setResult(response.data);
      if (onSetupComplete) {
        onSetupComplete(response.data);
      }
    } catch (err) {
      setError(err.response?.data?.error || "Failed to setup storage");
    } finally {
      setLoading(false);
    }
  };

  const getDefaultPaths = () => {
    const platform = navigator.platform.toLowerCase();
    if (platform.includes("win")) {
      return [
        "C:\\VigiLens\\Data",
        "D:\\Security\\VigiLens",
        "C:\\Users\\Public\\VigiLens",
      ];
    } else {
      return ["/var/lib/vigilens", "/home/vigilens-data", "/tmp/vigilens-data"];
    }
  };

  return (
    <div className="storage-quick-setup">
      <div className="setup-header">
        <BsFolderPlus className="setup-icon" />
        <div>
          <h3>Quick Storage Setup</h3>
          <p>
            Set up storage locations for video processing in just a few clicks
          </p>
        </div>
      </div>

      {!result && (
        <>
          <div className="setup-info">
            <div className="info-item">
              <BsLightbulb className="info-icon" />
              <div>
                <strong>Easy Setup</strong>
                <p>
                  Choose a base directory and we'll create organized folders for
                  your data
                </p>
              </div>
            </div>
            <div className="info-item">
              <BsHdd className="info-icon" />
              <div>
                <strong>Automatic Organization</strong>
                <p>
                  We'll create separate folders for processed videos and
                  temporary uploads
                </p>
              </div>
            </div>
          </div>

          <form onSubmit={handleQuickSetup} className="setup-form">
            <div className="form-group">
              <label htmlFor="basePath">Choose Base Directory</label>
              <input
                type="text"
                id="basePath"
                value={basePath}
                onChange={(e) => setBasePath(e.target.value)}
                placeholder="e.g., /home/security/vigilens or C:\Security\VigiLens"
                className="path-input"
              />
            </div>

            <div className="suggested-paths">
              <p className="suggested-label">Suggested paths:</p>
              <div className="path-suggestions">
                {getDefaultPaths().map((path, index) => (
                  <button
                    key={index}
                    type="button"
                    className="path-suggestion"
                    onClick={() => setBasePath(path)}
                  >
                    {path}
                  </button>
                ))}
              </div>
            </div>

            {error && (
              <div className="setup-error">
                <BsExclamationTriangle />
                {error}
              </div>
            )}

            <button
              type="submit"
              className="setup-button"
              disabled={loading || !basePath.trim()}
            >
              {loading ? (
                <>
                  <div className="loading-spinner"></div>
                  Setting up...
                </>
              ) : (
                <>
                  <BsFolderPlus />
                  Create Storage Folders
                </>
              )}
            </button>
          </form>
        </>
      )}

      {result && (
        <div className="setup-result">
          <div className="result-header">
            <BsCheckCircle className="success-icon" />
            <h4>Setup Complete!</h4>
          </div>

          <div className="result-paths">
            <div className="path-result">
              <strong>Processed Data:</strong>
              <code>{result.processed_data_folder}</code>
            </div>
            <div className="path-result">
              <strong>Uploads:</strong>
              <code>{result.upload_folder}</code>
            </div>
          </div>

          <div className="result-message">
            <BsInfoCircle />
            {result.message}
          </div>

          {result.requires_admin_approval && (
            <div className="admin-notice">
              <BsExclamationTriangle />
              <p>
                <strong>Administrator Approval Required</strong>
                <br />
                The storage directories have been created and verified, but your
                administrator needs to apply these settings to the system.
              </p>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default StorageQuickSetup;
