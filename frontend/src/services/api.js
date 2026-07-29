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

// --- INCIDENT REVIEW ---
// outcome is one of "confirmed" | "false_positive" | "inconclusive"
export const reviewIncident = (id, outcome) =>
  apiClient.post(`/incidents/${id}/review`, { outcome });
export const getReviewStats = () => apiClient.get("/incidents/review-stats");

// --- NEW CAMERA ROUTES ---
export const getCameras = () => apiClient.get("/cameras");
export const updateCameras = (cameras) => apiClient.post("/cameras", cameras);

// ... (at the end of the file)
// --- NEW DASHBOARD STATS ROUTE ---
export const getDashboardStats = () => apiClient.get("/dashboard/stats");

// --- NEW TASK STATUS ROUTE ---
export const getTaskStatus = (taskId) =>
  apiClient.get(`/task_status/${taskId}`);

// --- USER MANAGEMENT ROUTES ---
export const getUsers = () => apiClient.get("/auth/users");
export const createUser = (userData) =>
  apiClient.post("/auth/create_user", userData);
export const updateUser = (userId, userData) =>
  apiClient.put(`/auth/users/${userId}`, userData);
export const deleteUser = (userId) => apiClient.delete(`/auth/users/${userId}`);

// --- SETTINGS ROUTES ---
export const getSettings = () => apiClient.get("/settings");
export const updateSettings = (settings) =>
  apiClient.post("/settings", settings);
export const validatePath = (path) =>
  apiClient.post("/settings/validate-path", { path });
export const getDiskUsage = () => apiClient.get("/settings/disk-usage");
export const quickStorageSetup = (basePath) =>
  apiClient.post("/storage/quick-setup", { base_path: basePath });

// Export apiClient as default
export default apiClient;
