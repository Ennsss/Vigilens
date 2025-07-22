// frontend/src/components/layout/ProtectedRoute.jsx
import React from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../../hooks/useAuth.jsx";

const ProtectedRoute = ({ children, allowedRoles }) => {
  const auth = useAuth();
  const location = useLocation();

  if (auth.loading) {
    return <div>Loading...</div>; // Or a spinner component
  }

  if (!auth.user) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (allowedRoles && !allowedRoles.includes(auth.user.role)) {
    // Redirect them to a page they have access to, or an unauthorized page
    return <Navigate to="/" replace />;
  }

  return children;
};

export default ProtectedRoute;
