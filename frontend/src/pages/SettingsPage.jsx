// frontend/src/pages/SettingsPage.jsx
import React, { useState, useEffect } from "react";
import {
  BsGear,
  BsFolderFill,
  BsCloudUpload,
  BsHddStack,
  BsCheckCircle,
  BsXCircle,
  BsSave,
  BsExclamationTriangle,
  BsInfoCircle,
  BsShield,
  BsPerson,
} from "react-icons/bs";
import {
  getSettings,
  updateSettings,
  validatePath,
  getDiskUsage,
} from "../services/api";
import { useAuth } from "../hooks/useAuth";
import "./SettingsPage.css";

const SettingsPage = () => {
  const { user } = useAuth();
  const [settings, setSettings] = useState({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [diskUsage, setDiskUsage] = useState({});
  const [pathValidation, setPathValidation] = useState({});
  const [formData, setFormData] = useState({
    processed_data_folder: "",
    upload_folder: "",
  });
  const [hasChanges, setHasChanges] = useState(false);
  const [saveMessage, setSaveMessage] = useState("");
  const [error, setError] = useState("");

  const isAdmin = user?.role === "admin";

  useEffect(() => {
    loadSettings();
    loadDiskUsage();
  }, []);

  const loadSettings = async () => {
    try {
      setLoading(true);
      const response = await getSettings();
      setSettings(response.data);
      setFormData({
        processed_data_folder: response.data.processed_data_folder?.value || "",
        upload_folder: response.data.upload_folder?.value || "",
      });
    } catch (err) {
      setError("Failed to load settings");
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const loadDiskUsage = async () => {
    try {
      const response = await getDiskUsage();
      setDiskUsage(response.data);
    } catch (err) {
      console.error("Failed to load disk usage:", err);
    }
  };

  const handleInputChange = (key, value) => {
    setFormData((prev) => ({
      ...prev,
      [key]: value,
    }));
    setHasChanges(true);

    // Clear previous validation for this field
    setPathValidation((prev) => ({
      ...prev,
      [key]: null,
    }));
  };

  const handleDirectorySelect = async (key) => {
    try {
      // Use the File System Access API if available (Chrome 86+)
      if ("showDirectoryPicker" in window) {
        const directoryHandle = await window.showDirectoryPicker();
        const path = directoryHandle.name;
        // For security reasons, we can't get the full path from the browser
        // So we'll prompt the user to enter the full path
        const fullPath = prompt(
          `Selected directory: ${path}\n\nPlease enter the full absolute path to this directory:`,
          `/home/user/${path}`
        );
        if (fullPath) {
          handleInputChange(key, fullPath);
          validatePathInput(key, fullPath);
        }
      } else {
        // Fallback: create a hidden file input for directory selection
        const input = document.createElement("input");
        input.type = "file";
        input.webkitdirectory = true;
        input.style.display = "none";

        input.onchange = (e) => {
          const files = e.target.files;
          if (files.length > 0) {
            // Get the directory path from the first file
            const filePath = files[0].webkitRelativePath;
            const dirName = filePath.split("/")[0];

            // Prompt user for the full path since we can't get it from browser
            const fullPath = prompt(
              `Selected directory: ${dirName}\n\nPlease enter the full absolute path to this directory:`,
              `/home/user/${dirName}`
            );
            if (fullPath) {
              handleInputChange(key, fullPath);
              validatePathInput(key, fullPath);
            }
          }
          document.body.removeChild(input);
        };

        document.body.appendChild(input);
        input.click();
      }
    } catch (error) {
      console.error("Directory selection error:", error);
      // If directory picker fails, user can still type manually
    }
  };

  const validatePathInput = async (key, path) => {
    if (!path) {
      setPathValidation((prev) => ({
        ...prev,
        [key]: { valid: false, error: "Path cannot be empty" },
      }));
      return;
    }

    try {
      const response = await validatePath(path);
      setPathValidation((prev) => ({
        ...prev,
        [key]: response.data,
      }));
    } catch (err) {
      setPathValidation((prev) => ({
        ...prev,
        [key]: { valid: false, error: "Failed to validate path" },
      }));
    }
  };

  const handleSave = async () => {
    setSaving(true);
    setError("");

    try {
      // Validate all paths before saving
      const validationPromises = Object.entries(formData).map(([key, value]) =>
        validatePath(value).then((response) => ({ key, ...response.data }))
      );

      const validations = await Promise.all(validationPromises);
      const hasInvalidPaths = validations.some((v) => !v.valid);

      if (hasInvalidPaths) {
        setError("Please fix all path validation errors before saving");
        setSaving(false);
        return;
      }

      await updateSettings(formData);
      setHasChanges(false);
      setSaveMessage("Settings saved successfully!");
      setTimeout(() => setSaveMessage(""), 3000);

      // Reload disk usage after saving
      await loadDiskUsage();
    } catch (err) {
      setError(err.response?.data?.error || "Failed to save settings");
    } finally {
      setSaving(false);
    }
  };

  const formatBytes = (bytes) => {
    if (!bytes) return "0 B";
    const sizes = ["B", "KB", "MB", "GB", "TB"];
    const i = Math.floor(Math.log(bytes) / Math.log(1024));
    return `${(bytes / Math.pow(1024, i)).toFixed(1)} ${sizes[i]}`;
  };

  const calculateUsagePercentage = (used, total) => {
    if (!used || !total) return 0;
    return Math.min((used / total) * 100, 100);
  };

  if (loading) {
    return (
      <div className="settings-page">
        <div style={{ textAlign: "center", padding: "50px" }}>
          <div className="loading-spinner"></div>
          <p>Loading settings...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="settings-page">
      <div className="settings-header">
        <BsGear className="settings-icon" />
        <div>
          <h1 className="settings-title">System Settings</h1>
          <p className="settings-subtitle">
            Configure data storage locations and system preferences
          </p>
        </div>
        {/* Role indicator */}
        <div className="role-indicator">
          <div className="role-badge admin">
            <BsShield /> Administrator
          </div>
        </div>
      </div>

      {error && (
        <div className="alert error">
          <BsXCircle />
          {error}
        </div>
      )}

      {!isAdmin ? (
        <div className="settings-content">
          <div className="alert error">
            <BsXCircle />
            Access Denied: System settings are restricted to administrators
            only. Please contact your administrator if you need access.
          </div>
        </div>
      ) : (
        <>
          <div className="settings-content">
            <div className="settings-card">
              <div className="card-header">
                <BsFolderFill className="card-icon" />
                <h2 className="card-title">Processed Data Storage</h2>
              </div>
              <p className="card-description">
                Configure where processed video clips, thumbnails, and incident
                data are stored. This is where all analyzed footage and
                AI-generated content will be saved.
              </p>

              <div className="form-group">
                <label className="form-label">Storage Directory Path</label>
                <p className="input-description">
                  Choose or type the absolute path where processed video clips,
                  thumbnails, and incident data will be stored. Click "Browse"
                  to open a directory picker or type the path manually.
                </p>
                <div className="input-group">
                  <input
                    type="text"
                    className={`form-input ${
                      pathValidation.processed_data_folder?.valid === false
                        ? "error"
                        : pathValidation.processed_data_folder?.valid === true
                        ? "success"
                        : ""
                    }`}
                    value={formData.processed_data_folder}
                    onChange={(e) =>
                      handleInputChange("processed_data_folder", e.target.value)
                    }
                    onBlur={(e) =>
                      validatePathInput("processed_data_folder", e.target.value)
                    }
                    placeholder="/path/to/processed/data"
                  />
                  <button
                    className="btn btn-outline"
                    onClick={() =>
                      handleDirectorySelect("processed_data_folder")
                    }
                    title="Browse for directory"
                  >
                    <BsFolderFill /> Browse
                  </button>
                  <button
                    className="btn btn-outline"
                    onClick={() =>
                      validatePathInput(
                        "processed_data_folder",
                        formData.processed_data_folder
                      )
                    }
                    disabled={!formData.processed_data_folder}
                  >
                    Validate
                  </button>
                </div>

                {pathValidation.processed_data_folder && (
                  <div
                    className={`path-validation ${
                      pathValidation.processed_data_folder.valid
                        ? "success"
                        : "error"
                    }`}
                  >
                    <div className="path-validation-detail">
                      <span
                        className={`validation-icon ${
                          pathValidation.processed_data_folder.valid
                            ? "success"
                            : "error"
                        }`}
                      >
                        {pathValidation.processed_data_folder.valid ? (
                          <BsCheckCircle />
                        ) : (
                          <BsXCircle />
                        )}
                      </span>
                      {pathValidation.processed_data_folder.valid
                        ? "Path is valid and accessible"
                        : pathValidation.processed_data_folder.error}
                    </div>
                    {pathValidation.processed_data_folder.valid && (
                      <>
                        <div className="path-validation-detail">
                          <BsInfoCircle className="validation-icon" />
                          <span>
                            Absolute path:{" "}
                            {pathValidation.processed_data_folder.absolute_path}
                          </span>
                        </div>
                        {pathValidation.processed_data_folder
                          .available_space_gb && (
                          <div className="path-validation-detail">
                            <BsHddStack className="validation-icon" />
                            <span>
                              Available space:{" "}
                              {
                                pathValidation.processed_data_folder
                                  .available_space_gb
                              }{" "}
                              GB
                            </span>
                          </div>
                        )}
                      </>
                    )}
                  </div>
                )}
              </div>
            </div>

            <div className="settings-card">
              <div className="card-header">
                <BsCloudUpload className="card-icon" />
                <h2 className="card-title">Upload Storage</h2>
              </div>
              <p className="card-description">
                Configure where uploaded videos are temporarily stored during
                analysis. Files in this location are processed and then
                typically moved or deleted.
              </p>

              <div className="form-group">
                <label className="form-label">Upload Directory Path</label>
                <p className="input-description">
                  Choose or type the absolute path where uploaded videos will be
                  temporarily stored during analysis. Click "Browse" to open a
                  directory picker or type the path manually.
                </p>
                <div className="input-group">
                  <input
                    type="text"
                    className={`form-input ${
                      pathValidation.upload_folder?.valid === false
                        ? "error"
                        : pathValidation.upload_folder?.valid === true
                        ? "success"
                        : ""
                    }`}
                    value={formData.upload_folder}
                    onChange={(e) =>
                      handleInputChange("upload_folder", e.target.value)
                    }
                    onBlur={(e) =>
                      validatePathInput("upload_folder", e.target.value)
                    }
                    placeholder="/path/to/uploads"
                  />
                  <button
                    className="btn btn-outline"
                    onClick={() => handleDirectorySelect("upload_folder")}
                    title="Browse for directory"
                  >
                    <BsFolderFill /> Browse
                  </button>
                  <button
                    className="btn btn-outline"
                    onClick={() =>
                      validatePathInput("upload_folder", formData.upload_folder)
                    }
                    disabled={!formData.upload_folder}
                  >
                    Validate
                  </button>
                </div>

                {pathValidation.upload_folder && (
                  <div
                    className={`path-validation ${
                      pathValidation.upload_folder.valid ? "success" : "error"
                    }`}
                  >
                    <div className="path-validation-detail">
                      <span
                        className={`validation-icon ${
                          pathValidation.upload_folder.valid
                            ? "success"
                            : "error"
                        }`}
                      >
                        {pathValidation.upload_folder.valid ? (
                          <BsCheckCircle />
                        ) : (
                          <BsXCircle />
                        )}
                      </span>
                      {pathValidation.upload_folder.valid
                        ? "Path is valid and accessible"
                        : pathValidation.upload_folder.error}
                    </div>
                    {pathValidation.upload_folder.valid && (
                      <>
                        <div className="path-validation-detail">
                          <BsInfoCircle className="validation-icon" />
                          <span>
                            Absolute path:{" "}
                            {pathValidation.upload_folder.absolute_path}
                          </span>
                        </div>
                        {pathValidation.upload_folder.available_space_gb && (
                          <div className="path-validation-detail">
                            <BsHddStack className="validation-icon" />
                            <span>
                              Available space:{" "}
                              {pathValidation.upload_folder.available_space_gb}{" "}
                              GB
                            </span>
                          </div>
                        )}
                      </>
                    )}
                  </div>
                )}
              </div>
            </div>

            {/* Storage Usage - Available to all users for monitoring */}
            <div className="settings-card disk-usage-card">
              <div className="card-header">
                <BsHddStack className="card-icon" />
                <h2 className="card-title">Storage Usage</h2>
              </div>
              <p className="card-description">
                Monitor disk usage for your configured storage locations
              </p>

              <div className="usage-grid">
                {Object.entries(diskUsage).map(([key, usage]) => (
                  <div key={key} className="usage-item">
                    <div className="usage-header">
                      <BsFolderFill />
                      <h3 className="usage-title">
                        {key === "processed_data"
                          ? "Processed Data"
                          : "Uploads"}
                      </h3>
                    </div>
                    <p className="usage-path">{usage.path}</p>

                    <div className="usage-stats">
                      <div className="stat-item">
                        <p className="stat-value">{usage.used_gb} GB</p>
                        <p className="stat-label">Used</p>
                      </div>
                      <div className="stat-item">
                        <p className="stat-value">
                          {usage.available_gb || "N/A"} GB
                        </p>
                        <p className="stat-label">Available</p>
                      </div>
                    </div>

                    {usage.total_gb && (
                      <div className="progress-bar">
                        <div
                          className="progress-fill"
                          style={{
                            width: `${calculateUsagePercentage(
                              usage.used_bytes,
                              usage.total_bytes
                            )}%`,
                          }}
                        ></div>
                      </div>
                    )}
                  </div>
                ))}
              </div>

              <button
                className="btn btn-secondary"
                onClick={loadDiskUsage}
                style={{ marginTop: "20px" }}
              >
                Refresh Usage Data
              </button>
            </div>
          </div>
        </>
      )}

      {hasChanges && (
        <div className="floating-action">
          <button
            className="settings-fab"
            onClick={handleSave}
            disabled={saving}
            title="Save Changes"
          >
            {saving ? <div className="loading-spinner"></div> : <BsSave />}
          </button>
        </div>
      )}

      {saveMessage && (
        <div className="save-indicator show">
          <BsCheckCircle style={{ marginRight: "8px" }} />
          {saveMessage}
        </div>
      )}
    </div>
  );
};

export default SettingsPage;
