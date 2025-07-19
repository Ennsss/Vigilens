// frontend/src/pages/UploadPage.jsx
import React, { useState, useRef, useEffect } from "react";
import { Link } from "react-router-dom";
import { uploadVideo, getTaskStatus } from "../services/api.js";
import { generateVideoThumbnail } from "../services/videoUtils.js";
import "./UploadPage.css";
import {
  FiVideo,
  FiX,
  FiCheckCircle,
  FiLoader,
  FiAlertTriangle,
  FiUploadCloud,
} from "react-icons/fi";

const UploadPage = () => {
  const [filesData, setFilesData] = useState([]);
  const fileInputRef = useRef(null);

  useEffect(() => {
    const tasksToPoll = filesData.filter(
      (f) => ["uploading", "processing"].includes(f.status) && f.taskId
    );
    if (tasksToPoll.length === 0) return;

    const interval = setInterval(async () => {
      let active_tasks = 0;
      for (const task of tasksToPoll) {
        if (!["complete", "error"].includes(task.status)) {
          active_tasks++;
          try {
            const response = await getTaskStatus(task.taskId);
            const { status, incident_id, progress } = response.data;
            setFilesData((prevData) =>
              prevData.map((f) =>
                f.taskId === task.taskId
                  ? { ...f, status, incidentId: incident_id, progress }
                  : f
              )
            );
          } catch (error) {
            console.error(
              `Failed to get status for task ${task.taskId}`,
              error
            );
            setFilesData((prevData) =>
              prevData.map((f) =>
                f.taskId === task.taskId
                  ? { ...f, status: "error", progress: 0 }
                  : f
              )
            );
          }
        }
      }
      if (active_tasks === 0) {
        clearInterval(interval);
      }
    }, 2000);

    return () => clearInterval(interval);
  }, [filesData]);

  const handleFileSelection = (newFiles) => {
    const videoFiles = Array.from(newFiles)
      .filter((file) => file.type.startsWith("video/"))
      .map((file) => ({
        file,
        status: "pending",
        name: file.name,
        taskId: null,
        incidentId: null,
        progress: 0,
        thumbnailSrc: "loading",
      }));

    setFilesData((prevFiles) => [...prevFiles, ...videoFiles]);

    videoFiles.forEach((videoFile) => {
      generateVideoThumbnail(videoFile.file)
        .then((thumb) => {
          setFilesData((prevData) =>
            prevData.map((data) =>
              data.file === videoFile.file
                ? { ...data, thumbnailSrc: thumb }
                : data
            )
          );
        })
        .catch(() => {
          setFilesData((prevData) =>
            prevData.map((data) =>
              data.file === videoFile.file
                ? { ...data, thumbnailSrc: "error" }
                : data
            )
          );
        });
    });
  };

  const handleAnalyze = async () => {
    setFilesData((prev) =>
      prev.map((f) =>
        f.status === "pending" ? { ...f, status: "uploading", progress: 5 } : f
      )
    );

    const pendingFiles = filesData.filter((f) => f.status === "pending");
    for (const data of pendingFiles) {
      try {
        const response = await uploadVideo(data.file);
        const { task_id } = response.data;
        setFilesData((prev) =>
          prev.map((f) =>
            f.file === data.file
              ? { ...f, status: "processing", taskId: task_id, progress: 10 }
              : f
          )
        );
      } catch (error) {
        console.error(`Failed to upload ${data.file.name}`, error);
        setFilesData((prev) =>
          prev.map((f) =>
            f.file === data.file ? { ...f, status: "error" } : f
          )
        );
      }
    }
  };

  const handleRemoveFile = (index) =>
    setFilesData((p) => p.filter((_, i) => i !== index));
  const handleClearAll = () => setFilesData([]);
  const handleSelectClick = () => fileInputRef.current.click();

  const isWorking = filesData.some((f) =>
    ["uploading", "processing"].includes(f.status)
  );
  const hasPending = filesData.some((f) => f.status === "pending");

  const StatusIcon = ({ status, incidentId }) => {
    if (status === "complete") {
      return incidentId ? (
        <Link to={`/incident/${incidentId}`}>
          <FiCheckCircle className="status-icon complete" />
        </Link>
      ) : (
        <FiCheckCircle className="status-icon no-anomaly" />
      );
    }
    if (status === "error")
      return <FiAlertTriangle className="status-icon error" />;
    return null;
  };

  return (
    <div className="upload-page-container">
      <div className="upload-box">
        <input
          type="file"
          ref={fileInputRef}
          onChange={(e) => {
            if (e.target.files) handleFileSelection(e.target.files);
            e.target.value = null;
          }}
          style={{ display: "none" }}
          accept="video/*"
          multiple
        />
        <div className="upload-header">
          <h3>Upload Video for Post-Event Analysis</h3>
        </div>

        <div className="upload-body">
          {filesData.length === 0 ? (
            <div
              className="drag-drop-zone"
              onClick={handleSelectClick}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                handleFileSelection(e.dataTransfer.files);
              }}
            >
              <div className="drag-drop-icon">
                <FiUploadCloud />
              </div>
              <p>Drag & Drop or Click to Select Video(s)</p>
            </div>
          ) : (
            <div className="file-list-container">
              {filesData.map((data, index) => (
                <div key={`${data.name}-${index}`} className="file-list-item">
                  <div className="thumbnail-container">
                    {data.thumbnailSrc === "loading" && (
                      <div className="thumbnail-loading-spinner"></div>
                    )}
                    {data.thumbnailSrc !== "loading" &&
                      data.thumbnailSrc !== "error" && (
                        <img
                          src={data.thumbnailSrc}
                          alt={data.name}
                          className="thumbnail-preview"
                        />
                      )}
                    {data.thumbnailSrc === "error" && (
                      <div className="thumbnail-error">
                        <FiVideo />
                      </div>
                    )}
                  </div>
                  <div className="file-details">
                    <span className="file-list-name">{data.name}</span>
                    <div className="progress-bar-container">
                      <div
                        className="progress-bar"
                        style={{ width: `${data.progress || 0}%` }}
                      ></div>
                    </div>
                    <span className="file-status">
                      {data.status === "processing"
                        ? `Analyzing... ${data.progress || 0}%`
                        : data.status}
                      {data.status === "complete" &&
                        !data.incidentId &&
                        " (No anomaly found)"}
                    </span>
                  </div>
                  <div className="status-icon-container">
                    <StatusIcon
                      status={data.status}
                      incidentId={data.incidentId}
                    />
                  </div>
                  <button
                    className="remove-file-btn"
                    onClick={() => handleRemoveFile(index)}
                    disabled={isWorking}
                  >
                    <FiX />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="upload-footer">
          {filesData.length > 0 && !isWorking ? (
            <button className="page-btn select-btn" onClick={handleClearAll}>
              Clear All
            </button>
          ) : (
            <button
              className="page-btn select-btn"
              onClick={handleSelectClick}
              disabled={isWorking}
            >
              Add More
            </button>
          )}
          <button
            className="page-btn analyze-btn"
            onClick={handleAnalyze}
            disabled={!hasPending || isWorking}
          >
            Analyze
          </button>
        </div>
      </div>
    </div>
  );
};

export default UploadPage;
