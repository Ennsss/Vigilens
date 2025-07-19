// frontend/src/services/api.js
import axios from "axios";

const API_BASE_URL = "/api";

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: { "Content-Type": "application/json" },
});

// --- VIDEO ROUTES (Unchanged) ---
export const uploadVideo = (file, onUploadProgress) => {
  const formData = new FormData();
  formData.append("video", file);
  return apiClient.post("/upload", formData, {
    headers: { "Content-Type": "multipart/form-data" },
    onUploadProgress,
  });
};
export const getIncidents = () => apiClient.get("/incidents");
export const getIncidentById = (id) => apiClient.get(`/incidents/${id}`);

// --- NEW CAMERA ROUTES ---
export const getCameras = () => apiClient.get("/cameras");
export const updateCameras = (cameras) => apiClient.post("/cameras", cameras);

// ... (at the end of the file)
// --- NEW DASHBOARD STATS ROUTE ---
export const getDashboardStats = () => apiClient.get("/dashboard/stats");

// --- NEW TASK STATUS ROUTE ---
export const getTaskStatus = (taskId) =>
  apiClient.get(`/task_status/${taskId}`);
