// frontend/src/hooks/useAuth.jsx
import { createContext, useContext, useState, useEffect } from "react";
import api from "../services/api";

const AuthContext = createContext(null);

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const checkStatus = async () => {
      try {
        const response = await api.get("/auth/status");
        if (response.data.is_logged_in) {
          setUser(response.data.user);
        }
      } catch (error) {
        console.error("Could not fetch auth status", error);
      } finally {
        setLoading(false);
      }
    };
    checkStatus();
  }, []);

  const login = async (username, password) => {
    const response = await api.post("/auth/login", { username, password });
    setUser(response.data.user);
    return response;
  };

  const logout = async () => {
    await api.post("/auth/logout");
    setUser(null);
  };

  const value = { user, login, logout, loading };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

// Fast Refresh prefers one component per module, but the provider and its
// hook belong together and seven modules import the hook from here. Splitting
// the file would churn all of them for a dev-ergonomics rule.
// eslint-disable-next-line react-refresh/only-export-components
export const useAuth = () => {
  return useContext(AuthContext);
};
