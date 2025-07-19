// frontend/src/App.jsx
import React from "react";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import DashboardPage from "./pages/DashboardPage.jsx";
import IncidentReviewPage from "./pages/IncidentReviewPage.jsx";
import UploadPage from "./pages/UploadPage.jsx";
import CamerasPage from "./pages/CamerasPage.jsx";
import IncidentViewPage from "./pages/IncidentViewPage.jsx"; // <-- IMPORT NEW PAGE
import Navbar from "./components/layout/Navbar.jsx";
import "./App.css";

function App() {
  return (
    <BrowserRouter>
      <div className="app-container">
        <Navbar />
        <main className="main-content">
          <Routes>
            <Route path="/" element={<DashboardPage />} />
            {/* --- NEW ROUTE FOR FULL INCIDENT LIST --- */}
            <Route path="/incidents" element={<IncidentViewPage />} />
            <Route path="/incident/:id" element={<IncidentReviewPage />} />
            <Route path="/upload" element={<UploadPage />} />
            <Route path="/cameras" element={<CamerasPage />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}

export default App;
